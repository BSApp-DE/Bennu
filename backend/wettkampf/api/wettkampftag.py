from collections import defaultdict

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from vereinsverwaltung.models import Verein
from vereinsverwaltung.utils import (
    ausrichter_wettkampftag_kwargs, darf_liga_schreiben, darf_wettkampftag_ausrichten, is_ausrichter,
    is_ligaleiter, verwaltete_liga_ids,
)
from ._helpers import _can
from .scoring import _advance_bracket_round, _is_ko_wettkampftag
from django.db import IntegrityError, transaction

from ..models import Liga, Match, Veranstaltung, Wettkampftag, WettkampftagPin, WettkampftagToken
from ..schemas import (
    AdvanceBracketResponse, CreateWettkampftagSchema, UpdateWettkampftagSchema,
    WettkampftagPinSchema, WettkampftagSchema, WettkampftagVerbindungenSchema,
)


def _wettkampftag_out(w: Wettkampftag) -> dict:
    total = getattr(w, '_total_matches', None)
    scored = getattr(w, '_scored_matches', None)
    if total is None:
        total = w.matches.count()
        scored = w.matches.filter(matchpunkte__isnull=False).count()
    return {
        'id': w.id,
        'event_id': w.veranstaltung_id,
        'event_name': w.veranstaltung.name,
        'event_phase': w.veranstaltung.phase,
        'day_number': w.tag,
        'date': w.datum,
        'street': w.strasse,
        'postal_code': w.plz,
        'location_name': w.ortsname,
        'location_info': w.ortsinfo,
        'start_time': w.beginn,
        'host_id': w.ausrichter_id,
        'host_name': w.ausrichter.name if w.ausrichter else None,
        'host_authorized': w.ausrichter_berechtigt,
        'total_matches': total,
        'scored_matches': scored,
        'league_mode': w.veranstaltung.liga.modus,
    }



def _pruefe_token_zugriff(user, liga_id: int) -> None:
    """Zugangscode der Extern-API: nur Staff und (Co-)Verantwortliche der Liga — auch nicht der Ausrichter."""
    if not (user.is_staff or liga_id in verwaltete_liga_ids(user)):
        raise HttpError(403, 'Forbidden')


def _pin_out(pin: WettkampftagPin) -> dict:
    return {'code': pin.code, 'valid_until': pin.valid_until, 'is_valid': pin.is_valid}


def _verbindung_out(c: WettkampftagToken) -> dict:
    # Bewusst ohne c.token — der Klartext ist ein gültiger Bearer-Token.
    return {
        'id': c.id,
        'device_name': c.geraetename,
        'fingerprint': c.fingerprint,
        'connected_since': c.connected_since,
        'last_active': c.last_active,
        'expires_at': c.expires_at,
        'is_valid': c.is_valid,
    }


@api_controller('/wettkampftage', auth=RollenJWTAuth(), tags=['Wettkampftage'])
class WettkampftagController:

    @route.get('', response=list[WettkampftagSchema])
    def list_wettkampftage(self, request, event_id: int | None = None):
        veranstaltung_id = event_id
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        qs = Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter')
        if veranstaltung_id is not None:
            qs = qs.filter(veranstaltung_id=veranstaltung_id)
        elif is_ligaleiter(request.user):
            liga_ids = list(verwaltete_liga_ids(request.user))
            qs = qs.filter(veranstaltung__liga_id__in=liga_ids)
        elif is_ausrichter(request.user):
            qs = qs.filter(**ausrichter_wettkampftag_kwargs(request.user))
        qs = qs.annotate(
            _total_matches=Count('matches', distinct=True),
            _scored_matches=Count('matches', filter=Q(matches__matchpunkte__isnull=False), distinct=True),
        )
        return [_wettkampftag_out(w) for w in qs.order_by('datum', 'id')]

    @route.get('/{wettkampftag_id}', response=WettkampftagSchema)
    def get_wettkampftag(self, request, wettkampftag_id: int):
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        qs = Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter')
        if is_ligaleiter(request.user):
            liga_ids = list(verwaltete_liga_ids(request.user))
            qs = qs.filter(veranstaltung__liga_id__in=liga_ids)
        elif is_ausrichter(request.user):
            qs = qs.filter(**ausrichter_wettkampftag_kwargs(request.user))
        w = get_object_or_404(qs, id=wettkampftag_id)
        return _wettkampftag_out(w)

    @route.post('', response=WettkampftagSchema)
    def create_wettkampftag(self, request, data: CreateWettkampftagSchema):
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=data.event_id)
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.add_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        if v.liga.modus == Liga.Modus.KOSYSTEM:
            existing_count = Wettkampftag.objects.filter(veranstaltung=v).count()
            if existing_count >= 1:
                raise HttpError(409, 'KO-Modus erlaubt nur 1 Wettkampftag pro Veranstaltung')
        if Wettkampftag.objects.filter(veranstaltung=v, tag=data.day_number).exists():
            raise HttpError(409, f'Tag {data.day_number} existiert bereits')
        ausrichter = get_object_or_404(Verein, id=data.host_id) if data.host_id else None
        w = Wettkampftag.objects.create(
            veranstaltung=v,
            tag=data.day_number,
            datum=data.date,
            strasse=data.street,
            plz=data.postal_code,
            ortsname=data.location_name,
            ortsinfo=data.location_info,
            beginn=data.start_time,
            ausrichter=ausrichter,
            ausrichter_berechtigt=data.host_authorized,
        )
        return _wettkampftag_out(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter').get(id=w.id)
        )

    @route.patch('/{wettkampftag_id}', response=WettkampftagSchema)
    def update_wettkampftag(self, request, wettkampftag_id: int, data: UpdateWettkampftagSchema):
        w = get_object_or_404(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter'),
            id=wettkampftag_id,
        )
        if not darf_liga_schreiben(request.user, w.veranstaltung.liga_id, 'wettkampf.change_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        if w.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        if data.day_number is not None:
            w.tag = data.day_number
        if data.date is not None:
            w.datum = data.date
        if data.street is not None:
            w.strasse = data.street
        if data.postal_code is not None:
            w.plz = data.postal_code
        if data.location_name is not None:
            w.ortsname = data.location_name
        if data.location_info is not None:
            w.ortsinfo = data.location_info
        if data.start_time is not None:
            w.beginn = data.start_time
        if 'host_id' in data.model_fields_set:
            w.ausrichter = get_object_or_404(Verein, id=data.host_id) if data.host_id else None
        if data.host_authorized is not None:
            w.ausrichter_berechtigt = data.host_authorized
        w.save()
        return _wettkampftag_out(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter').get(id=w.id)
        )

    @route.delete('/{wettkampftag_id}', response={204: None})
    def delete_wettkampftag(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        if not darf_liga_schreiben(request.user, w.veranstaltung.liga_id, 'wettkampf.delete_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        if w.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        w.delete()
        return 204, None

    @route.post('/{wettkampftag_id}/token', response=WettkampftagPinSchema, tags=['Wettkampftage'])
    def generate_token(self, request, wettkampftag_id: int):
        """Erzeugt einen neuen Einmal-PIN; ersetzt nur den offenen PIN, bestehende Verbindungen bleiben."""
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _pruefe_token_zugriff(request.user, w.veranstaltung.liga_id)
        for _ in range(10):  # Kollision mit fremdem PIN (unique code) → neu würfeln
            try:
                with transaction.atomic():
                    WettkampftagPin.objects.filter(wettkampftag=w).delete()
                    pin = WettkampftagPin.create_for(w, request.user)
                    pin.save()
                break
            except IntegrityError:
                continue
        else:
            raise HttpError(503, 'PIN konnte nicht erzeugt werden, bitte erneut versuchen')
        return _pin_out(pin)

    @route.get('/{wettkampftag_id}/token', response=WettkampftagVerbindungenSchema, tags=['Wettkampftage'])
    def get_token(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _pruefe_token_zugriff(request.user, w.veranstaltung.liga_id)
        pin = WettkampftagPin.objects.filter(wettkampftag=w).first()
        connections = list(WettkampftagToken.objects.filter(wettkampftag=w).order_by('connected_since', 'id'))
        if pin is None and not connections:
            raise HttpError(404, 'Kein Token vorhanden')
        return {
            'pin': _pin_out(pin) if pin else None,
            'connections': [_verbindung_out(c) for c in connections],
            'app_link': w.app_link,
        }

    @route.delete('/{wettkampftag_id}/token', response={204: None}, tags=['Wettkampftage'])
    def delete_token(self, request, wettkampftag_id: int):
        """Widerruft nur den offenen PIN; Verbindungen bleiben bestehen."""
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _pruefe_token_zugriff(request.user, w.veranstaltung.liga_id)
        deleted, _ = WettkampftagPin.objects.filter(wettkampftag=w).delete()
        if not deleted:
            raise HttpError(404, 'Kein Token vorhanden')
        return 204, None

    @route.delete('/{wettkampftag_id}/verbindungen/{verbindung_id}', response={204: None}, tags=['Wettkampftage'])
    def disconnect_connection(self, request, wettkampftag_id: int, verbindung_id: int):
        """Trennt eine App; deren Bearer-Token ist sofort ungültig."""
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _pruefe_token_zugriff(request.user, w.veranstaltung.liga_id)
        # IDOR: Verbindung muss zu genau diesem Wettkampftag gehören.
        deleted, _ = WettkampftagToken.objects.filter(id=verbindung_id, wettkampftag=w).delete()
        if not deleted:
            raise HttpError(404, 'Verbindung nicht gefunden')
        return 204, None

    @route.delete('/{wettkampftag_id}/verbindungen', response={204: None}, tags=['Wettkampftage'])
    def disconnect_all_connections(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _pruefe_token_zugriff(request.user, w.veranstaltung.liga_id)
        WettkampftagToken.objects.filter(wettkampftag=w).delete()
        return 204, None

    @route.post('/{wettkampftag_id}/advance-bracket', response=AdvanceBracketResponse, tags=['Durchführung'])
    def advance_bracket(self, request, wettkampftag_id: int, dry_run: bool = False):
        wtag = get_object_or_404(
            Wettkampftag.objects.select_related('veranstaltung__liga'),
            id=wettkampftag_id,
        )
        v = wtag.veranstaltung
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not is_own:
            if is_ausrichter(request.user):
                # Issue #72 — Die Rolle Ausrichter besitzt change_match (seed_roles.py); die frühere
                # Bedingung `not has_perm('change_match')` übersprang deshalb den Wettkampftag-/
                # Zeitfenster-Check für echte Ausrichter komplett. Ausrichter werden immer geprüft.
                if not darf_wettkampftag_ausrichten(request.user, wtag):
                    raise HttpError(403, 'Forbidden')
                from datetime import date as _date
                if not wtag.datum or abs((wtag.datum - _date.today()).days) > 1:
                    raise HttpError(403, 'Bracket-Fortschaltung nur am Wettkampftag (±1 Tag) möglich')
            else:
                # Issue #87 — change_match (z. B. Ligaleiter) allein genügt nicht: Zuständigkeit ergibt
                # sich ausschließlich über is_own (verwaltete_liga_ids); fremde Ligen sind ausgeschlossen.
                raise HttpError(403, 'Forbidden')
        if not _is_ko_wettkampftag(wtag):
            raise HttpError(400, 'Bracket-Fortschaltung nur im KO-Modus verfügbar')
        if v.phase != Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Bracket-Fortschaltung nur in Phase Laufend möglich')

        all_matches = list(
            Match.objects.filter(wettkampftag=wtag)
            .select_related('mannschaft')
            .order_by('nr', 'begegnung', 'scheibennummer')
        )

        matches_by_round: dict[int, list[Match]] = defaultdict(list)
        for m in all_matches:
            matches_by_round[m.nr].append(m)

        highest_scored = 0
        for nr in sorted(matches_by_round.keys(), reverse=True):
            if all(m.matchpunkte is not None for m in matches_by_round[nr]):
                highest_scored = nr
                break

        if highest_scored == 0:
            raise HttpError(400, 'Keine vollständig gescorte Runde gefunden')

        advanced_rounds, updated_matches = _advance_bracket_round(
            wtag, highest_scored, dry_run=dry_run
        )

        return {
            'advanced_rounds': advanced_rounds,
            'updated_matches': updated_matches,
        }
