import datetime
from collections import defaultdict
from typing import Optional

from django.shortcuts import get_object_or_404
from ninja import Schema
from ninja_extra import api_controller, route

from einstellungen.models import AppSetting
from .api import _get_tabelle, _calc_satz_summe
from .models import Liga, Veranstaltung, Wettkampftag, Match, Passe
from .schemas import TabellenEintragSchema


class PublicLigaSchema(Schema):
    id: int
    name: str
    disziplin_name: str
    region_name: str
    uebergeordnete_liga_id: Optional[int]


class PublicVeranstaltungSchema(Schema):
    id: int
    sportjahr: int
    phase: int


class PublicWettkampftagSchema(Schema):
    id: int
    tag: int
    datum: datetime.date


# ── Detail-Schemas für die Liga-Detailseite ───────────────────────────────────

class PublicWettkampftagDetailSchema(Schema):
    id: int
    tag: int
    datum: datetime.date
    ortsname: str
    strasse: str
    plz: str
    ortsinfo: str
    beginn: str
    ausrichter_name: Optional[str]


class PublicVeranstaltungDetailSchema(Schema):
    id: int
    sportjahr: int
    phase: int
    wettkampftage: list[PublicWettkampftagDetailSchema]


class PublicLigaDetailSchema(Schema):
    id: int
    name: str
    beschreibung: str
    disziplin_name: str
    region_name: str
    uebergeordnete_liga_id: Optional[int]
    uebergeordnete_liga_name: Optional[str]
    aktuelle_veranstaltung: Optional[PublicVeranstaltungDetailSchema]


class BegegnungErgebnisSchema(Schema):
    nr: int
    begegnung: int
    mannschaft_id: Optional[int]
    mannschaft_name: Optional[str]
    satz1: Optional[int]
    satz2: Optional[int]
    satz3: Optional[int]
    satz4: Optional[int]
    satz5: Optional[int]
    gegner_id: Optional[int]
    gegner_name: Optional[str]
    gegner_satz1: Optional[int]
    gegner_satz2: Optional[int]
    gegner_satz3: Optional[int]
    gegner_satz4: Optional[int]
    gegner_satz5: Optional[int]
    satzpunkte_heim: Optional[int]
    satzpunkte_gast: Optional[int]
    matchpunkte_heim: Optional[int]
    matchpunkte_gast: Optional[int]


@api_controller('/public', auth=None, tags=['Public'])
class PublicController:

    @route.get('/ligen', response=list[PublicLigaSchema])
    def list_ligen(self, request):
        return [
            {
                'id': l.id,
                'name': l.name,
                'disziplin_name': l.disziplin.name,
                'region_name': l.region.region_name,
                'uebergeordnete_liga_id': l.uebergeordnete_liga_id,
            }
            for l in Liga.objects.select_related('disziplin', 'region').order_by(
                'region__region_name', 'name'
            )
        ]

    @route.get('/ligen/{liga_id}', response=PublicLigaDetailSchema)
    def get_liga(self, request, liga_id: int):
        l = get_object_or_404(
            Liga.objects.select_related('disziplin', 'region', 'uebergeordnete_liga'),
            id=liga_id,
        )

        # Aktuelles Sportjahr aus den Einstellungen
        year_default = str(datetime.date.today().year)
        aktuelles_sportjahr = int(AppSetting.get('aktuelles_sportjahr', year_default))

        # Veranstaltung für das aktuelle Sportjahr suchen (Laufend oder Abgeschlossen)
        va = (
            Veranstaltung.objects
            .filter(liga=l, sportjahr=aktuelles_sportjahr, phase__in=[2, 3])
            .first()
        )

        aktuelle_veranstaltung = None
        if va:
            wtage = list(
                Wettkampftag.objects
                .filter(veranstaltung=va)
                .select_related('ausrichter')
                .order_by('tag')
            )
            aktuelle_veranstaltung = {
                'id': va.id,
                'sportjahr': va.sportjahr,
                'phase': va.phase,
                'wettkampftage': [
                    {
                        'id': w.id,
                        'tag': w.tag,
                        'datum': w.datum,
                        'ortsname': w.ortsname,
                        'strasse': w.strasse,
                        'plz': w.plz,
                        'ortsinfo': w.ortsinfo,
                        'beginn': w.beginn,
                        'ausrichter_name': w.ausrichter.name if w.ausrichter else None,
                    }
                    for w in wtage
                ],
            }

        return {
            'id': l.id,
            'name': l.name,
            'beschreibung': l.beschreibung,
            'disziplin_name': l.disziplin.name,
            'region_name': l.region.region_name,
            'uebergeordnete_liga_id': l.uebergeordnete_liga_id,
            'uebergeordnete_liga_name': l.uebergeordnete_liga.name if l.uebergeordnete_liga else None,
            'aktuelle_veranstaltung': aktuelle_veranstaltung,
        }

    @route.get('/veranstaltungen', response=list[PublicVeranstaltungSchema])
    def list_veranstaltungen(self, request, liga_id: int):
        return [
            {'id': v.id, 'sportjahr': v.sportjahr, 'phase': v.phase}
            for v in Veranstaltung.objects.filter(
                liga_id=liga_id, phase__in=[2, 3]
            ).order_by('-sportjahr')
        ]

    @route.get('/wettkampftage', response=list[PublicWettkampftagSchema])
    def list_wettkampftage(self, request, veranstaltung_id: int):
        return [
            {'id': w.id, 'tag': w.tag, 'datum': w.datum}
            for w in Wettkampftag.objects.filter(
                veranstaltung_id=veranstaltung_id
            ).order_by('tag')
        ]

    @route.get('/tabelle/{veranstaltung_id}', response=list[TabellenEintragSchema])
    def get_tabelle_public(self, request, veranstaltung_id: int, before_tag: Optional[int] = None):
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id, phase__in=[2, 3])
        return _get_tabelle(v, before_tag=before_tag)

    @route.get('/ergebnisse/{wettkampftag_id}', response=list[BegegnungErgebnisSchema])
    def get_ergebnisse(self, request, wettkampftag_id: int):
        wt = get_object_or_404(Wettkampftag, id=wettkampftag_id)

        matches = list(
            Match.objects
            .filter(wettkampftag=wt)
            .select_related('mannschaft__verein')
            .order_by('nr', 'scheibennummer')
        )

        passen_by_match: dict = defaultdict(list)
        for p in Passe.objects.filter(match__wettkampftag=wt).only(
            'match_id', 'lfd_nr', 'ringzahl_pfeil1', 'ringzahl_pfeil2'
        ):
            passen_by_match[p.match_id].append(p)

        grouped: dict = defaultdict(list)
        for m in matches:
            grouped[(m.nr, m.begegnung)].append(m)

        def _name(match):
            if not match.mannschaft_id:
                return None
            try:
                return f'{match.mannschaft.verein.name} {match.mannschaft.nummer}'
            except Exception:
                return None

        result = []
        for (nr, beg), pair in sorted(grouped.items()):
            if len(pair) != 2:
                continue
            heim = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
            gast = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])

            result.append({
                'nr': nr,
                'begegnung': beg,
                'mannschaft_id': heim.mannschaft_id,
                'mannschaft_name': _name(heim),
                'satz1': _calc_satz_summe(heim, 1, passen_by_match),
                'satz2': _calc_satz_summe(heim, 2, passen_by_match),
                'satz3': _calc_satz_summe(heim, 3, passen_by_match),
                'satz4': _calc_satz_summe(heim, 4, passen_by_match),
                'satz5': _calc_satz_summe(heim, 5, passen_by_match),
                'gegner_id': gast.mannschaft_id,
                'gegner_name': _name(gast),
                'gegner_satz1': _calc_satz_summe(gast, 1, passen_by_match),
                'gegner_satz2': _calc_satz_summe(gast, 2, passen_by_match),
                'gegner_satz3': _calc_satz_summe(gast, 3, passen_by_match),
                'gegner_satz4': _calc_satz_summe(gast, 4, passen_by_match),
                'gegner_satz5': _calc_satz_summe(gast, 5, passen_by_match),
                'satzpunkte_heim': heim.satzpunkte,
                'satzpunkte_gast': gast.satzpunkte,
                'matchpunkte_heim': heim.matchpunkte,
                'matchpunkte_gast': gast.matchpunkte,
            })

        return result
