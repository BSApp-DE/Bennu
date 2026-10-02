from collections import defaultdict

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from vereinsverwaltung.models import Verein
from vereinsverwaltung.utils import (
    ausrichter_wettkampftag_kwargs, darf_wettkampftag_ausrichten, is_ausrichter, is_ligaleiter, verwaltete_liga_ids,
)
from ._helpers import _can
from .scoring import _advance_bracket_round, _is_ko_wettkampftag
from ..models import Liga, Match, Veranstaltung, Wettkampftag, WettkampftagToken
from ..schemas import (
    AdvanceBracketResponse, CreateWettkampftagSchema, UpdateWettkampftagSchema,
    WettkampftagSchema, WettkampftagTokenSchema,
)


def _wettkampftag_out(w: Wettkampftag) -> dict:
    total = getattr(w, '_total_matches', None)
    scored = getattr(w, '_scored_matches', None)
    if total is None:
        total = w.matches.count()
        scored = w.matches.filter(matchpunkte__isnull=False).count()
    return {
        'id': w.id,
        'veranstaltung_id': w.veranstaltung_id,
        'veranstaltung_name': w.veranstaltung.name,
        'veranstaltung_phase': w.veranstaltung.phase,
        'tag': w.tag,
        'datum': w.datum,
        'strasse': w.strasse,
        'plz': w.plz,
        'ortsname': w.ortsname,
        'ortsinfo': w.ortsinfo,
        'beginn': w.beginn,
        'ausrichter_id': w.ausrichter_id,
        'ausrichter_name': w.ausrichter.name if w.ausrichter else None,
        'ausrichter_berechtigt': w.ausrichter_berechtigt,
        'total_matches': total,
        'scored_matches': scored,
        'liga_modus': w.veranstaltung.liga.modus,
    }


@api_controller('/wettkampftage', auth=JWTAuth(), tags=['Wettkampftage'])
class WettkampftagController:

    @route.get('', response=list[WettkampftagSchema])
    def list_wettkampftage(self, request, veranstaltung_id: int | None = None):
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
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=data.veranstaltung_id)
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.add_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        if v.liga.modus == Liga.Modus.KOSYSTEM:
            existing_count = Wettkampftag.objects.filter(veranstaltung=v).count()
            if existing_count >= 1:
                raise HttpError(409, 'KO-Modus erlaubt nur 1 Wettkampftag pro Veranstaltung')
        if Wettkampftag.objects.filter(veranstaltung=v, tag=data.tag).exists():
            raise HttpError(409, f'Tag {data.tag} existiert bereits')
        ausrichter = get_object_or_404(Verein, id=data.ausrichter_id) if data.ausrichter_id else None
        w = Wettkampftag.objects.create(
            veranstaltung=v,
            tag=data.tag,
            datum=data.datum,
            strasse=data.strasse,
            plz=data.plz,
            ortsname=data.ortsname,
            ortsinfo=data.ortsinfo,
            beginn=data.beginn,
            ausrichter=ausrichter,
            ausrichter_berechtigt=data.ausrichter_berechtigt,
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
        is_own = w.veranstaltung.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if w.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        if data.tag is not None:
            w.tag = data.tag
        if data.datum is not None:
            w.datum = data.datum
        if data.strasse is not None:
            w.strasse = data.strasse
        if data.plz is not None:
            w.plz = data.plz
        if data.ortsname is not None:
            w.ortsname = data.ortsname
        if data.ortsinfo is not None:
            w.ortsinfo = data.ortsinfo
        if data.beginn is not None:
            w.beginn = data.beginn
        if 'ausrichter_id' in data.model_fields_set:
            w.ausrichter = get_object_or_404(Verein, id=data.ausrichter_id) if data.ausrichter_id else None
        if data.ausrichter_berechtigt is not None:
            w.ausrichter_berechtigt = data.ausrichter_berechtigt
        w.save()
        return _wettkampftag_out(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter').get(id=w.id)
        )

    @route.delete('/{wettkampftag_id}', response={204: None})
    def delete_wettkampftag(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        is_own = w.veranstaltung.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.delete_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if w.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        w.delete()
        return 204, None

    @route.post('/{wettkampftag_id}/token', response=WettkampftagTokenSchema, tags=['Wettkampftage'])
    def generate_token(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        is_own = w.veranstaltung.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        WettkampftagToken.objects.filter(wettkampftag=w).delete()
        token = WettkampftagToken.create_for(w, request.user)
        token.save()
        return {'code': token.code, 'expires_at': token.expires_at, 'is_valid': token.is_valid,
                'app_link': token.app_link}

    @route.get('/{wettkampftag_id}/token', response=WettkampftagTokenSchema, tags=['Wettkampftage'])
    def get_token(self, request, wettkampftag_id: int):
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        try:
            token = WettkampftagToken.objects.get(wettkampftag_id=wettkampftag_id)
        except WettkampftagToken.DoesNotExist:
            raise HttpError(404, 'Kein Token vorhanden')
        return {'code': token.code, 'expires_at': token.expires_at, 'is_valid': token.is_valid,
                'app_link': token.app_link}

    @route.delete('/{wettkampftag_id}/token', response={204: None}, tags=['Wettkampftage'])
    def delete_token(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        is_own = w.veranstaltung.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        deleted, _ = WettkampftagToken.objects.filter(wettkampftag=w).delete()
        if not deleted:
            raise HttpError(404, 'Kein Token vorhanden')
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
