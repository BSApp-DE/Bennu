from datetime import date as _date

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from vereinsverwaltung.utils import darf_wettkampftag_ausrichten, is_ausrichter, is_ligaleiter, verwaltete_liga_ids
from ._helpers import _can
from .scoring import (
    _calc_satzpunkte_only, _calc_und_speichere_punkte, _is_ko_match,
    _match_out_with_passen, ersetze_passen, )
from ..models import Match, Veranstaltung
from ..schemas import BegegnungSchema, SchusszettelSaveSchema


@api_controller('/schusszettel', auth=RollenJWTAuth(), tags=['Durchführung'])
class SchusszettelController:

    @route.get('/{match_id}', response=BegegnungSchema)
    def get_begegnung(self, request, match_id: int):
        if not _can(request.user, 'wettkampf.view_match'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Match.objects.select_related('wettkampftag__veranstaltung'), id=match_id)
        pair = list(
            Match.objects.filter(
                wettkampftag=m.wettkampftag, nr=m.nr, begegnung=m.begegnung
            ).select_related('mannschaft__verein')
            .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        )
        if len(pair) != 2:
            raise HttpError(404, 'Begegnung nicht gefunden')
        home = next((x for x in pair if x.scheibennummer % 2 == 1), pair[0])
        away = next((x for x in pair if x.scheibennummer % 2 == 0), pair[1])
        return {
            'number': m.nr,
            'pairing': m.begegnung,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        }

    @route.post('', response=BegegnungSchema)
    def save_schusszettel(self, request, data: SchusszettelSaveSchema):
        if not _can(request.user, 'wettkampf.change_match'):
            raise HttpError(403, 'Forbidden')

        match_home = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung__liga', 'mannschaft__verein'),
            id=data.match_home.id
        )
        match_away = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung__liga', 'mannschaft__verein'),
            id=data.match_away.id
        )

        if match_home.wettkampftag_id != match_away.wettkampftag_id or match_home.begegnung != match_away.begegnung:
            raise HttpError(400, 'Matches gehören nicht zur gleichen Begegnung')

        veranstaltung = match_home.wettkampftag.veranstaltung
        if is_ligaleiter(request.user) and veranstaltung.liga_id not in verwaltete_liga_ids(request.user):
            raise HttpError(403, 'Forbidden')

        if veranstaltung.phase != Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Schusszettel nur in Phase Laufend änderbar')

        if is_ausrichter(request.user) and not request.user.has_perm('wettkampf.change_wettkampftag'):
            wtag = match_home.wettkampftag
            if not darf_wettkampftag_ausrichten(request.user, wtag):
                raise HttpError(403, 'Forbidden')
            if not wtag.datum or abs((wtag.datum - _date.today()).days) > 1:
                raise HttpError(403, 'Schusszettel können nur am Wettkampftag (±1 Tag) gespeichert werden')

        # Beide Matches + Passen + Punkteberechnung atomar: ein Fehler (z. B. fremder Schütze,
        # fehlender Vorteil) darf die bisher gespeicherten Passen nicht gelöscht zurücklassen.
        with transaction.atomic():
            self._speichere(match_home, match_away, data)

        from ..tasks import plane_saison_simulation  # Issue #196: entprellte Saison-Prognose
        plane_saison_simulation(veranstaltung.id)

        from benachrichtigungen.triggers import notify_match_saved  # Issue #212: Telegram-Hinweise
        notify_match_saved(match_home, match_away)

        pair = list(
            Match.objects.filter(
                wettkampftag=match_home.wettkampftag,
                nr=match_home.nr,
                begegnung=match_home.begegnung,
            ).select_related('mannschaft__verein')
            .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        )
        home = next((x for x in pair if x.scheibennummer % 2 == 1), pair[0])
        away = next((x for x in pair if x.scheibennummer % 2 == 0), pair[1])
        return {
            'number': match_home.nr,
            'pairing': match_home.begegnung,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        }

    @staticmethod
    def _speichere(match_home, match_away, data):
        for match, match_input in [(match_home, data.match_home), (match_away, data.match_away)]:
            for i in range(1, 6):
                setattr(match, f'strafpunkte_satz{i}', getattr(match_input, f'penalty_points_set{i}'))
            match.save(update_fields=[f'strafpunkte_satz{i}' for i in range(1, 6)])
            ersetze_passen(match, [
                (p.team_member_id, p.sequence_number, p.ring_value_arrow1, p.ring_value_arrow2)
                for p in match_input.volleys
            ])

        if _is_ko_match(match_home):
            sp_home, sp_away = _calc_satzpunkte_only(match_home, match_away)
            if sp_home == 5 and sp_away == 5:
                vh = data.match_home.advantage_home
                if vh is None:
                    raise HttpError(400, 'Vorteil bei 5:5-Satzgleichstand erforderlich (KO-Modus)')
                match_home.vorteil_heim = vh
                match_away.vorteil_heim = vh
                match_home.save(update_fields=['vorteil_heim'])
                match_away.save(update_fields=['vorteil_heim'])

        _calc_und_speichere_punkte(match_home, match_away)
