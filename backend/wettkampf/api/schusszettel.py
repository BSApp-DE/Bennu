from datetime import date as _date, timedelta

from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from vereinsverwaltung.utils import ausrichter_verein_ids, is_ausrichter
from ..models import Mannschaftsmitglied, Match, Passe, Wettkampftag
from .. import print_views
from ..schemas import BegegnungSchema, SchusszettelSaveSchema
from ._constants import _DOKUMENTE
from ._helpers import _can
from .scoring import (
    _calc_satzpunkte_only, _calc_und_speichere_punkte, _is_ko_match,
    _match_out_with_passen, _matches_to_begegnungen,
)


@api_controller('/schusszettel', auth=JWTAuth(), tags=['Durchführung'])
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
            'nr': m.nr,
            'begegnung': m.begegnung,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        }

    @route.post('', response=BegegnungSchema)
    def save_schusszettel(self, request, data: SchusszettelSaveSchema):
        if not _can(request.user, 'wettkampf.change_match'):
            raise HttpError(403, 'Forbidden')

        match_home = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung__liga', 'mannschaft__verein'), id=data.match_home.id
        )
        match_away = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung__liga', 'mannschaft__verein'), id=data.match_away.id
        )

        if match_home.wettkampftag_id != match_away.wettkampftag_id or match_home.begegnung != match_away.begegnung:
            raise HttpError(400, 'Matches gehören nicht zur gleichen Begegnung')

        if is_ausrichter(request.user) and not request.user.has_perm('wettkampf.change_wettkampftag'):
            wtag = match_home.wettkampftag
            if wtag.ausrichter_id not in ausrichter_verein_ids(request.user):
                raise HttpError(403, 'Forbidden')
            if not wtag.datum or abs((wtag.datum - _date.today()).days) > 1:
                raise HttpError(403, 'Schusszettel können nur am Wettkampftag (±1 Tag) gespeichert werden')

        for match, match_input in [(match_home, data.match_home), (match_away, data.match_away)]:
            for i in range(1, 6):
                setattr(match, f'strafpunkte_satz{i}', getattr(match_input, f'strafpunkte_satz{i}'))
            match.save(update_fields=[f'strafpunkte_satz{i}' for i in range(1, 6)])

            Passe.objects.filter(match=match).delete()

            for passe_input in match_input.passen:
                mm = get_object_or_404(
                    Mannschaftsmitglied.objects.select_related('vereinsmitglied'),
                    id=passe_input.mannschaftsmitglied_id,
                    mannschaft=match.mannschaft,
                )
                Passe.objects.create(
                    match=match,
                    mannschaftsmitglied=mm,
                    lfd_nr=passe_input.lfd_nr,
                    ringzahl_pfeil1=passe_input.ringzahl_pfeil1,
                    ringzahl_pfeil2=passe_input.ringzahl_pfeil2,
                )

        if _is_ko_match(match_home):
            sp_home, sp_away = _calc_satzpunkte_only(match_home, match_away)
            if sp_home == 5 and sp_away == 5:
                vh = data.match_home.vorteil_heim
                if vh is None:
                    raise HttpError(400, 'Vorteil bei 5:5-Satzgleichstand erforderlich (KO-Modus)')
                match_home.vorteil_heim = vh
                match_away.vorteil_heim = vh
                match_home.save(update_fields=['vorteil_heim'])
                match_away.save(update_fields=['vorteil_heim'])

        _calc_und_speichere_punkte(match_home, match_away)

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
            'nr': match_home.nr,
            'begegnung': match_home.begegnung,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        }


@api_controller('/wettkampftage/{wettkampftag_id}/print', auth=JWTAuth(), tags=['Druckdaten'])
class DruckdatenController:

    @route.get('/{dokument}')
    def print_dokument(self, request, wettkampftag_id: int, dokument: str):
        if dokument not in _DOKUMENTE:
            raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_DOKUMENTE)}')
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        wtag = get_object_or_404(
            Wettkampftag.objects.select_related(
                'veranstaltung__liga', 'veranstaltung__ligaleiter', 'ausrichter'
            ).prefetch_related('veranstaltung__wettkampftage'),
            id=wettkampftag_id,
        )
        if dokument == 'rueckennummern':
            return print_views.build_rueckennummern(wtag)
        if dokument == 'lizenzen':
            return print_views.build_lizenzen(wtag)
        if dokument == 'setzliste':
            return print_views.build_setzliste(wtag)
        if dokument == 'bogenkontrollliste':
            return print_views.build_bogenkontrollliste(wtag)
        if dokument == 'meldezettel':
            return print_views.build_meldezettel(wtag)
        base_url = request.build_absolute_uri('/').rstrip('/')
        return print_views.build_schusszettel(wtag, base_url)
