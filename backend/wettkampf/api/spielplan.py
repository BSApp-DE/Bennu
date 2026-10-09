from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from vereinsverwaltung.utils import verwaltete_liga_ids
from ._constants import _KO_SPIELPLAENE, _SPIELPLAENE
from ._helpers import _can
from .scoring import _get_ranked_mannschaften, _get_tabelle, _matches_to_begegnungen, _vorteil_wettkampftag_vor
from ..models import Liga, Mannschaft, Match, Veranstaltung, Wettkampftag
from ..schemas import BegegnungSchema, StartaufstellungSchema, TabellenEintragSchema


@api_controller('/veranstaltungen/{veranstaltung_id}/tabelle', auth=JWTAuth(), tags=['Durchführung'])
class TabelleController:

    @route.get('', response=list[TabellenEintragSchema])
    def get_tabelle(
            self, request, veranstaltung_id: int, before_tag: int | None = None,
            wettkampftag_id: int | None = None,
    ):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        vorteil_wettkampftag = (
            get_object_or_404(Wettkampftag, id=wettkampftag_id, veranstaltung=v)
            if wettkampftag_id is not None else None
        )
        ohne_vorteil = False
        if vorteil_wettkampftag is None and before_tag is not None:
            # Tabelle vor dem Spielplan von Tag N+1: Stern von Tag N fließt in die Sortierung ein (Issue #107)
            vorteil_wettkampftag = _vorteil_wettkampftag_vor(v, before_tag)
            ohne_vorteil = vorteil_wettkampftag is None  # erster Tag: kein Vortag, kein Stern
        return _get_tabelle(
            v, before_tag=before_tag, vorteil_wettkampftag=vorteil_wettkampftag, ohne_vorteil=ohne_vorteil
        )

    @route.post('/startaufstellung', response=list[TabellenEintragSchema])
    def set_startaufstellung(self, request, veranstaltung_id: int, data: StartaufstellungSchema):
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_veranstaltung') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        mannschaften = list(Mannschaft.objects.filter(veranstaltung=v))
        id_set = {m.id for m in mannschaften}
        if set(data.mannschaft_ids) != id_set:
            raise HttpError(400, 'Mannschaft-IDs stimmen nicht mit der Veranstaltung überein')
        for pos, mid in enumerate(data.mannschaft_ids, 1):
            Mannschaft.objects.filter(id=mid).update(startposition=pos)
        return _get_tabelle(v)


@api_controller('/wettkampftage/{wettkampftag_id}/spielplan', auth=JWTAuth(), tags=['Durchführung'])
class SpielplanController:

    @route.get('', response=list[BegegnungSchema])
    def get_spielplan(self, request, wettkampftag_id: int):
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        wtag = get_object_or_404(Wettkampftag, id=wettkampftag_id)
        return _matches_to_begegnungen(wtag)

    @route.post('', response=list[BegegnungSchema])
    def create_spielplan(self, request, wettkampftag_id: int):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung__liga'), id=wettkampftag_id)
        v = wtag.veranstaltung
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase != Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Spielplan nur in Phase Laufend erstellbar')

        mannschaften = list(Mannschaft.objects.filter(veranstaltung=v).select_related('verein'))
        if len(mannschaften) != v.groesse:
            raise HttpError(
                409,
                f'Anzahl Mannschaften ({len(mannschaften)}) stimmt nicht mit Ligagröße ({v.groesse}) überein'
            )

        Match.objects.filter(wettkampftag=wtag).delete()

        if v.liga.modus == Liga.Modus.KOSYSTEM:
            return self._create_ko_spielplan(wtag, v, mannschaften)
        else:
            return self._create_satzsystem_spielplan(wtag, v, mannschaften)

    def _create_satzsystem_spielplan(self, wtag, v, mannschaften):
        ranked = _get_ranked_mannschaften(v, before_tag=wtag.tag)
        if v.custom_spielplan is not None:
            template = [tuple(r) for r in v.custom_spielplan]
        else:
            template = _SPIELPLAENE.get(v.groesse)
        if not template:
            raise HttpError(400, f'Kein Spielplan für Ligagröße {v.groesse}')

        for nr, begegnung, home_pos, away_pos in template:
            scheibe_home = (begegnung - 1) * 2 + 1
            scheibe_away = (begegnung - 1) * 2 + 2
            home_mannschaft = ranked[home_pos - 1] if home_pos != 0 else None
            away_mannschaft = ranked[away_pos - 1] if away_pos != 0 else None
            Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=home_mannschaft, scheibennummer=scheibe_home,
            )
            Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=away_mannschaft, scheibennummer=scheibe_away,
            )

        return _matches_to_begegnungen(wtag)

    def _create_ko_spielplan(self, wtag, v, mannschaften):
        positions = sorted([m.startposition for m in mannschaften if m.startposition is not None])
        expected = list(range(1, v.groesse + 1))
        if positions != expected:
            raise HttpError(
                400,
                f'Setzliste unvollständig: erwartet Positionen 1..{v.groesse}, gefunden {positions}'
            )

        if v.custom_spielplan is not None:
            template = [tuple(r) for r in v.custom_spielplan]
        else:
            template = _KO_SPIELPLAENE.get(v.groesse)
        if not template:
            raise HttpError(400, f'Kein KO-Spielplan für {v.groesse} Mannschaften')

        ranked = sorted(mannschaften, key=lambda m: m.startposition or 999)

        matches_by_beg: dict[tuple[int, int], tuple] = {}

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            home_mannschaft = ranked[home_pos - 1] if home_pos != 0 else None
            away_mannschaft = ranked[away_pos - 1] if away_pos != 0 else None

            home_match = Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=beg,
                mannschaft=home_mannschaft, scheibennummer=scheibe_home,
            )
            away_match = Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=beg,
                mannschaft=away_mannschaft, scheibennummer=scheibe_away,
            )
            matches_by_beg[(nr, beg)] = (home_match, away_match)

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            if parent_nr != 0 and parent_home != 0 and parent_away != 0:
                parent_home_tuple = matches_by_beg.get((parent_nr, parent_home))
                parent_away_tuple = matches_by_beg.get((parent_nr, parent_away))
                if parent_home_tuple and parent_away_tuple:
                    current_tuple = matches_by_beg[(nr, beg)]
                    parent_home_match = parent_home_tuple[0]
                    parent_away_match = parent_away_tuple[0]
                    current_tuple[0].bracket_parent_home = parent_home_match
                    current_tuple[0].bracket_parent_away = parent_away_match
                    current_tuple[0].save()
                    current_tuple[1].bracket_parent_home = parent_home_match
                    current_tuple[1].bracket_parent_away = parent_away_match
                    current_tuple[1].save()

        return _matches_to_begegnungen(wtag)

    @route.delete('', response={204: None})
    def delete_spielplan(self, request, wettkampftag_id: int):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        v = wtag.veranstaltung
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        Match.objects.filter(wettkampftag=wtag).delete()
        return 204, None
