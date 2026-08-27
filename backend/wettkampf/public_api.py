import datetime
from collections import defaultdict
from typing import Any, Optional

from django.shortcuts import get_object_or_404
from ninja import Schema
from ninja_extra import api_controller, route

from einstellungen.models import AppSetting
from .api import _get_tabelle, _calc_satz_summe
from .models import Liga, Veranstaltung, Wettkampftag, Match, Passe, Mannschaft
from .schemas import TabellenEintragSchema


class PublicLigaSchema(Schema):
    id: int
    name: str
    disziplin_name: str
    region_name: str
    uebergeordnete_liga_id: Optional[int]
    logo_url: Optional[str]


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


class PublicLigaDateiSchema(Schema):
    id: int
    name: str
    is_pdf: bool


class PublicLigaDetailSchema(Schema):
    id: int
    name: str
    beschreibung: str
    disziplin_name: str
    region_name: str
    uebergeordnete_liga_id: Optional[int]
    uebergeordnete_liga_name: Optional[str]
    logo_url: Optional[str]
    dateien: list[PublicLigaDateiSchema]
    aktuelle_veranstaltung: Optional[PublicVeranstaltungDetailSchema]
    modus: int


class PublicMannschaftSchema(Schema):
    id: int
    name: str


class SchuetzeSchnittSchema(Schema):
    vereinsmitglied_id: int
    name: str
    rueckennummer: Optional[int]
    tag_schnitte: list[Optional[float]]
    saison_schnitt: Optional[float]


class SchuetzeSchnittAlleSchema(Schema):
    vereinsmitglied_id: int
    name: str
    verein_name: str
    tag_schnitte: list[Optional[float]]
    saison_schnitt: Optional[float]


class PfeilwertSatzSchema(Schema):
    pfeil1: Optional[int]
    pfeil2: Optional[int]


class SchuetzePfeilwerteMatchSchema(Schema):
    vereinsmitglied_id: int
    name: str
    rueckennummer: Optional[int]
    match_nr: int
    saetze: list[PfeilwertSatzSchema]
    schnitt: Optional[float]


# ── Verein-Statistik-Schemas ─────────────────────────────────────────────────

class PublicRegionSchema(Schema):
    id: int
    name: str
    kuerzel: str
    parent_id: Optional[int]
    logo_url: Optional[str]


class PublicVereinListSchema(Schema):
    id: int
    name: str
    region: str
    region_id: int
    logo_url: Optional[str]


class PublicVereinMannschaftVaSchema(Schema):
    id: int
    liga_name: str
    saison: str


class PublicVereinMannschaftSchema(Schema):
    id: int
    nummer: int
    veranstaltung: PublicVereinMannschaftVaSchema


class PublicVereinDetailSchema(Schema):
    id: int
    name: str
    region: str
    region_id: int
    logo_url: Optional[str]
    website: str
    description: str
    email: str
    gegruendet: Optional[int]
    mannschaften: list[PublicVereinMannschaftSchema]


class PublicMannschaftMitgliedSchema(Schema):
    id: int  # Vereinsmitglied.id — für spätere Verlinkung zur Schützen-Profilseite
    vorname: str
    nachname: str
    rueckennummer: Optional[int]


class PublicMannschaftVereinSchema(Schema):
    id: int
    name: str


class PublicMannschaftVeranstaltungSchema(Schema):
    id: int
    liga_name: str
    saison: str


class PublicMannschaftDetailSchema(Schema):
    id: int
    name: str
    nummer: int
    beschreibung: str
    foto_url: Optional[str]
    verein: PublicMannschaftVereinSchema
    veranstaltung: Optional[PublicMannschaftVeranstaltungSchema]
    mitglieder: list[PublicMannschaftMitgliedSchema]


class PublicSchuetzeVereinSchema(Schema):
    id: int
    name: str


class PublicSchuetzeStatistikSchema(Schema):
    veranstaltung_id: int
    liga_name: str
    saison: str
    schnitt: Optional[float]


class PublicSchuetzeDetailSchema(Schema):
    id: int
    vorname: str
    nachname: str
    bio: str
    foto_url: Optional[str]
    verein: PublicSchuetzeVereinSchema
    statistiken: list[PublicSchuetzeStatistikSchema]


class VereinSchuetzeSchnittSchema(Schema):
    vereinsmitglied_id: int
    name: str
    disziplin_name: str
    schnitte: dict  # {sportjahr(int): schnitt(float)} – JSON keys become strings


class VereinSchuetzenSchnittResponseSchema(Schema):
    sportjahre: list[int]
    schuetzen: list[VereinSchuetzeSchnittSchema]


class VereinTabellenverlaufPunktSchema(Schema):
    tag: int
    platz: int


class VereinTabellenverlaufSerieSchema(Schema):
    sportjahr: int
    label: str
    punkte: list[VereinTabellenverlaufPunktSchema]


class VereinTabellenverlaufLigaSchema(Schema):
    liga_id: int
    liga_name: str
    serien: list[VereinTabellenverlaufSerieSchema]


class BegegnungErgebnisSchema(Schema):
    match_id: int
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


class MatchSchuetzeSchema(Schema):
    vereinsmitglied_id: int
    name: str
    rueckennummer: Optional[int]
    passen: list[PfeilwertSatzSchema]
    schnitt: Optional[float]


class MatchTeamSchema(Schema):
    mannschaft_id: Optional[int]
    mannschaft_name: Optional[str]
    scheibennummer: int
    satzpunkte: Optional[int]
    matchpunkte: Optional[int]
    saetze: list[Optional[int]]
    strafpunkte: list[int]
    schuetzen: list[MatchSchuetzeSchema]


class PublicMatchDetailSchema(Schema):
    match_id: int
    nr: int
    begegnung: int
    wettkampftag_id: int
    wettkampftag_tag: int
    datum: datetime.date
    liga_id: int
    liga_name: str
    heim: MatchTeamSchema
    gast: MatchTeamSchema


# ── KO-Bracket-Schemas ───────────────────────────────────────────────────────

class BracketTeamSchema(Schema):
    mannschaft_id: Optional[int]
    mannschaft_name: Optional[str]
    placeholder: Optional[str]
    satzpunkte: Optional[int]
    matchpunkte: Optional[int]
    ist_sieger: bool


class BracketMatchSchema(Schema):
    match_id: int
    nr: int
    begegnung: int
    heim: BracketTeamSchema
    gast: BracketTeamSchema
    stechen_ausstehend: bool
    bracket_parent_home_id: Optional[int]
    bracket_parent_away_id: Optional[int]


class BracketRundSchema(Schema):
    nr: int
    label: str
    ist_f3_runde: bool
    matches: list[BracketMatchSchema]


class PublicBracketSchema(Schema):
    liga_id: int
    veranstaltung_id: int
    groesse: int
    runden: list[BracketRundSchema]


_KO_RUNDEN_LABELS: dict[int, dict[int, str]] = {
    # Bronze-Finale hat die niedrigere Rundennummer (zuerst gespielt), Gold-Finale die höchste.
    4: {1: 'Halbfinale', 2: 'Spiel um Platz 3', 3: 'Finale'},
    8: {1: 'Viertelfinale', 2: 'Halbfinale', 3: 'Spiel um Platz 3', 4: 'Finale'},
}


def _ko_round_labels(groesse: int, max_round: int) -> dict[int, str]:
    if groesse in _KO_RUNDEN_LABELS:
        return _KO_RUNDEN_LABELS[groesse]
    labels: dict[int, str] = {}
    for nr in range(1, max_round + 1):
        if nr == max_round:
            labels[nr] = 'Finale'
        elif nr == max_round - 1:
            labels[nr] = 'Spiel um Platz 3'
        elif nr == max_round - 2:
            labels[nr] = 'Halbfinale'
        elif nr == max_round - 3:
            labels[nr] = 'Viertelfinale'
        else:
            labels[nr] = f'Runde {nr}'
    return labels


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
                'logo_url': l.logo.url if l.logo else None,
            }
            for l in Liga.objects.select_related('disziplin', 'region').order_by(
                'region__region_name', 'name'
            )
        ]

    @route.get('/ligen/{liga_id}', response=PublicLigaDetailSchema)
    def get_liga(self, request, liga_id: int):
        l = get_object_or_404(
            Liga.objects.select_related('disziplin', 'region', 'uebergeordnete_liga')
            .prefetch_related('dateien'),
            id=liga_id,
        )

        # Aktuelles Sportjahr aus den Einstellungen
        year_default = str(datetime.date.today().year)
        aktuelles_sportjahr = int(AppSetting.get('aktuelles_sportjahr', year_default))

        # Veranstaltung für das aktuelle Sportjahr suchen (unabhängig von der Phase)
        va = (
            Veranstaltung.objects
            .filter(liga=l, sportjahr=aktuelles_sportjahr)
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
            'logo_url': l.logo.url if l.logo else None,
            # Issue #25: nie die rohe /media/-URL exponieren, Downloads laufen über
            # /api/ligen/{id}/dateien/{id}/download (siehe wettkampf/api/liga.py).
            'dateien': [
                {'id': d.id, 'name': d.name, 'is_pdf': d.datei.name.lower().endswith('.pdf')}
                for d in l.dateien.all()
            ],
            'aktuelle_veranstaltung': aktuelle_veranstaltung,
            'modus': l.modus,
        }

    @route.get('/ligen/{liga_id}/bracket', response=PublicBracketSchema)
    def get_bracket(self, request, liga_id: int, veranstaltung_id: Optional[int] = None):
        from ninja.errors import HttpError
        l = get_object_or_404(Liga, id=liga_id)
        if l.modus != Liga.Modus.KOSYSTEM:
            raise HttpError(409, 'Bracket nur für KO-System-Ligen verfügbar')

        if veranstaltung_id is not None:
            va = get_object_or_404(Veranstaltung, id=veranstaltung_id, liga=l, phase__in=[2, 3])
        else:
            year_default = str(datetime.date.today().year)
            aktuelles_sportjahr = int(AppSetting.get('aktuelles_sportjahr', year_default))
            va = (
                Veranstaltung.objects
                .filter(liga=l, sportjahr=aktuelles_sportjahr, phase__in=[2, 3])
                .first()
            )
            if va is None:
                raise HttpError(404, 'Keine aktive Veranstaltung für diese Liga')

        wtag = Wettkampftag.objects.filter(veranstaltung=va).first()
        if wtag is None:
            raise HttpError(404, 'Kein Wettkampftag vorhanden')

        matches = list(
            Match.objects.filter(wettkampftag=wtag)
            .select_related(
                'mannschaft__verein',
                'bracket_parent_home',
                'bracket_parent_away',
            )
            .order_by('nr', 'begegnung', 'scheibennummer')
        )
        if not matches:
            return {'liga_id': liga_id, 'veranstaltung_id': va.id, 'groesse': va.groesse, 'runden': []}

        max_round = max(m.nr for m in matches)
        f3_nr = max_round - 1  # Bronze-Finale hat immer die niedrigere Rundennummer
        runden_labels = _ko_round_labels(va.groesse, max_round)

        grouped: dict = defaultdict(list)
        for m in matches:
            grouped[(m.nr, m.begegnung)].append(m)

        runden_map: dict[int, list] = defaultdict(list)
        for (nr, beg), pair in sorted(grouped.items()):
            if len(pair) != 2:
                continue
            heim = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
            gast = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
            ist_f3 = (nr == f3_nr)

            def _mannschaft_name(m):
                if not m.mannschaft:
                    return None
                return f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'

            def _placeholder(m, parent_match, ist_f3_runde, labels):
                if m.mannschaft_id is not None or parent_match is None:
                    return None
                p_label = labels.get(parent_match.nr, f'Runde {parent_match.nr}')
                qualifier = 'Verlierer aus' if ist_f3_runde else 'Sieger aus'
                return f'{qualifier} {p_label} {parent_match.begegnung}'

            def _ist_sieger(m, opp):
                if m.matchpunkte is None or opp.matchpunkte is None:
                    return False
                return m.matchpunkte > opp.matchpunkte

            stechen = (
                    heim.satzpunkte is not None
                    and heim.satzpunkte == 5
                    and gast.satzpunkte is not None
                    and gast.satzpunkte == 5
                    and heim.matchpunkte is None
                    and heim.vorteil_heim is None
            )

            runden_map[nr].append({
                'match_id': heim.id,
                'nr': nr,
                'begegnung': beg,
                'heim': {
                    'mannschaft_id': heim.mannschaft_id,
                    'mannschaft_name': _mannschaft_name(heim),
                    'placeholder': _placeholder(heim, heim.bracket_parent_home, ist_f3, runden_labels),
                    'satzpunkte': heim.satzpunkte,
                    'matchpunkte': heim.matchpunkte,
                    'ist_sieger': _ist_sieger(heim, gast),
                },
                'gast': {
                    'mannschaft_id': gast.mannschaft_id,
                    'mannschaft_name': _mannschaft_name(gast),
                    'placeholder': _placeholder(gast, heim.bracket_parent_away, ist_f3, runden_labels),
                    'satzpunkte': gast.satzpunkte,
                    'matchpunkte': gast.matchpunkte,
                    'ist_sieger': _ist_sieger(gast, heim),
                },
                'stechen_ausstehend': stechen,
                'bracket_parent_home_id': heim.bracket_parent_home_id,
                'bracket_parent_away_id': heim.bracket_parent_away_id,
            })

        runden_raw = [
            {
                'nr': nr,
                'label': runden_labels.get(nr, f'Runde {nr}'),
                'ist_f3_runde': (nr == f3_nr),
                'matches': runden_map[nr],
            }
            for nr in sorted(runden_map.keys())
        ]
        # Bracket-Darstellung: Bronze-Finale (F3) immer am rechten Rand,
        # auch wenn die Rundennummer niedriger ist als die des Gold-Finales.
        runden = sorted(runden_raw, key=lambda r: (1 if r['ist_f3_runde'] else 0, r['nr']))

        return {
            'liga_id': liga_id,
            'veranstaltung_id': va.id,
            'groesse': va.groesse,
            'runden': runden,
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

    @route.get('/mannschaften', response=list[PublicMannschaftSchema])
    def list_mannschaften(self, request, veranstaltung_id: int):
        va = get_object_or_404(Veranstaltung, id=veranstaltung_id, phase__in=[2, 3])
        return [
            {'id': m.id, 'name': f'{m.verein.name} {m.nummer}'}
            for m in Mannschaft.objects
            .filter(veranstaltung=va)
            .select_related('verein')
            .order_by('verein__name', 'nummer')
        ]

    @route.get('/statistik/schnitte', response=list[SchuetzeSchnittSchema])
    def get_statistik_schnitte(self, request, veranstaltung_id: int, mannschaft_id: int):
        from django.db.models import Sum, Count, F

        va = get_object_or_404(Veranstaltung, id=veranstaltung_id, phase__in=[2, 3])
        mannschaft = get_object_or_404(Mannschaft, id=mannschaft_id, veranstaltung=va)

        wettkampftage = list(
            Wettkampftag.objects.filter(veranstaltung=va).order_by('tag')
        )
        tag_numbers = [wt.tag for wt in wettkampftage]

        passen_agg = (
            Passe.objects
            .filter(
                match__wettkampftag__veranstaltung=va,
                mannschaftsmitglied__mannschaft=mannschaft,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'mannschaftsmitglied__vereinsmitglied_id',
                'mannschaftsmitglied__vereinsmitglied__vorname',
                'mannschaftsmitglied__vereinsmitglied__nachname',
                'mannschaftsmitglied__rueckennummer',
                'match__wettkampftag__tag',
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                count=Count('id'),
            )
        )

        shooters: dict = {}
        data: dict = {}
        for row in passen_agg:
            vm_id = row['mannschaftsmitglied__vereinsmitglied_id']
            tag = row['match__wettkampftag__tag']
            if vm_id not in shooters:
                shooters[vm_id] = {
                    'name': f"{row['mannschaftsmitglied__vereinsmitglied__vorname']} {row['mannschaftsmitglied__vereinsmitglied__nachname']}",
                    'rueckennummer': row['mannschaftsmitglied__rueckennummer'],
                }
            data[(vm_id, tag)] = (row['total'], row['count'])

        result = []
        for vm_id, info in sorted(shooters.items(), key=lambda x: (x[1]['rueckennummer'] or 999, x[0])):
            tag_schnitte = []
            total_all, count_all = 0, 0
            for tag_nr in tag_numbers:
                if (vm_id, tag_nr) in data:
                    total, count = data[(vm_id, tag_nr)]
                    tag_schnitte.append(round(total / (count * 2), 2))
                    total_all += total
                    count_all += count
                else:
                    tag_schnitte.append(None)
            result.append({
                'vereinsmitglied_id': vm_id,
                'name': info['name'],
                'rueckennummer': info['rueckennummer'],
                'tag_schnitte': tag_schnitte,
                'saison_schnitt': round(total_all / (count_all * 2), 2) if count_all else None,
            })
        return result

    @route.get('/statistik/schnitte/alle', response=list[SchuetzeSchnittAlleSchema])
    def get_statistik_schnitte_alle(self, request, veranstaltung_id: int):
        from django.db.models import Sum, Count, F

        va = get_object_or_404(Veranstaltung, id=veranstaltung_id, phase__in=[2, 3])

        wettkampftage = list(Wettkampftag.objects.filter(veranstaltung=va).order_by('tag'))
        tag_numbers = [wt.tag for wt in wettkampftage]

        passen_agg = (
            Passe.objects
            .filter(
                match__wettkampftag__veranstaltung=va,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'mannschaftsmitglied__vereinsmitglied_id',
                'mannschaftsmitglied__vereinsmitglied__vorname',
                'mannschaftsmitglied__vereinsmitglied__nachname',
                'mannschaftsmitglied__mannschaft__verein__name',
                'match__wettkampftag__tag',
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                count=Count('id'),
            )
        )

        shooters: dict = {}
        data: dict = {}
        for row in passen_agg:
            vm_id = row['mannschaftsmitglied__vereinsmitglied_id']
            tag = row['match__wettkampftag__tag']
            if vm_id not in shooters:
                shooters[vm_id] = {
                    'name': (
                        f"{row['mannschaftsmitglied__vereinsmitglied__vorname']} "
                        f"{row['mannschaftsmitglied__vereinsmitglied__nachname']}"
                    ),
                    'verein_name': row['mannschaftsmitglied__mannschaft__verein__name'],
                }
            data[(vm_id, tag)] = (row['total'], row['count'])

        result = []
        for vm_id, info in shooters.items():
            tag_schnitte = []
            total_all, count_all = 0, 0
            for tag_nr in tag_numbers:
                if (vm_id, tag_nr) in data:
                    total, count = data[(vm_id, tag_nr)]
                    tag_schnitte.append(round(total / (count * 2), 2))
                    total_all += total
                    count_all += count
                else:
                    tag_schnitte.append(None)
            result.append({
                'vereinsmitglied_id': vm_id,
                'name': info['name'],
                'verein_name': info['verein_name'],
                'tag_schnitte': tag_schnitte,
                'saison_schnitt': round(total_all / (count_all * 2), 2) if count_all else None,
            })

        result.sort(key=lambda x: (x['saison_schnitt'] is None, -(x['saison_schnitt'] or 0)))
        return result

    @route.get('/statistik/pfeilwerte', response=list[SchuetzePfeilwerteMatchSchema])
    def get_statistik_pfeilwerte(self, request, veranstaltung_id: int, mannschaft_id: int, wettkampftag_id: int):
        va = get_object_or_404(Veranstaltung, id=veranstaltung_id, phase__in=[2, 3])
        mannschaft = get_object_or_404(Mannschaft, id=mannschaft_id, veranstaltung=va)
        wt = get_object_or_404(Wettkampftag, id=wettkampftag_id, veranstaltung=va)

        passen = list(
            Passe.objects
            .filter(
                match__wettkampftag=wt,
                mannschaftsmitglied__mannschaft=mannschaft,
            )
            .select_related('match', 'mannschaftsmitglied__vereinsmitglied')
            .order_by(
                'mannschaftsmitglied__rueckennummer',
                'mannschaftsmitglied__vereinsmitglied_id',
                'match__nr',
                'lfd_nr',
            )
        )

        key_data: dict = {}
        for p in passen:
            vm_id = p.mannschaftsmitglied.vereinsmitglied_id
            match_nr = p.match.nr
            key = (vm_id, match_nr)
            if key not in key_data:
                vm = p.mannschaftsmitglied.vereinsmitglied
                key_data[key] = {
                    'vereinsmitglied_id': vm_id,
                    'name': f'{vm.vorname} {vm.nachname}',
                    'rueckennummer': p.mannschaftsmitglied.rueckennummer,
                    'saetze': {},
                }
            key_data[key]['saetze'][p.lfd_nr] = (p.ringzahl_pfeil1, p.ringzahl_pfeil2)

        result = []
        for (vm_id, match_nr), data in sorted(
                key_data.items(),
                key=lambda x: (x[1]['rueckennummer'] or 999, x[0][0], x[0][1]),
        ):
            saetze_dict = data['saetze']
            saetze = []
            total, count = 0, 0
            for i in range(1, 6):
                p1, p2 = saetze_dict.get(i, (None, None))
                saetze.append({'pfeil1': p1, 'pfeil2': p2})
                if p1 is not None and p2 is not None:
                    total += p1 + p2
                    count += 1
            result.append({
                'vereinsmitglied_id': vm_id,
                'name': data['name'],
                'rueckennummer': data['rueckennummer'],
                'match_nr': match_nr,
                'saetze': saetze,
                'schnitt': round(total / (count * 2), 2) if count else None,
            })
        return result

    @route.get('/matches/{match_id}', response=PublicMatchDetailSchema)
    def get_match_detail(self, request, match_id: int):
        heim = get_object_or_404(
            Match.objects.select_related(
                'mannschaft__verein',
                'wettkampftag__veranstaltung__liga__disziplin',
                'wettkampftag__veranstaltung__liga__region',
            ),
            id=match_id,
        )
        wt = heim.wettkampftag
        liga = wt.veranstaltung.liga

        # Find the partner (gast) match: same (nr, begegnung, wettkampftag), different scheibennummer parity
        gast = (
            Match.objects
            .filter(wettkampftag=wt, nr=heim.nr, begegnung=heim.begegnung)
            .exclude(id=heim.id)
            .select_related('mannschaft__verein')
            .first()
        )
        if not gast:
            from ninja.errors import HttpError
            raise HttpError(404, 'Partner match not found')

        # Ensure heim has odd scheibennummer, gast has even
        if heim.scheibennummer % 2 == 0:
            heim, gast = gast, heim

        def _build_team(match: Match) -> dict:
            passen = list(
                Passe.objects
                .filter(match=match)
                .select_related('mannschaftsmitglied__vereinsmitglied')
                .order_by('mannschaftsmitglied__rueckennummer', 'mannschaftsmitglied__vereinsmitglied_id', 'lfd_nr')
            )

            by_mm: dict = {}
            for p in passen:
                mm = p.mannschaftsmitglied
                vm_id = mm.vereinsmitglied_id
                if vm_id not in by_mm:
                    vm = mm.vereinsmitglied
                    by_mm[vm_id] = {
                        'vereinsmitglied_id': vm_id,
                        'name': f'{vm.vorname} {vm.nachname}',
                        'rueckennummer': mm.rueckennummer,
                        'saetze': {},
                    }
                by_mm[vm_id]['saetze'][p.lfd_nr] = (p.ringzahl_pfeil1, p.ringzahl_pfeil2)

            schuetzen = []
            for vm_id, data in sorted(
                    by_mm.items(),
                    key=lambda x: (x[1]['rueckennummer'] or 999, x[0]),
            ):
                passen_list = []
                total, count = 0, 0
                for i in range(1, 6):
                    p1, p2 = data['saetze'].get(i, (None, None))
                    passen_list.append({'pfeil1': p1, 'pfeil2': p2})
                    if p1 is not None and p2 is not None:
                        total += p1 + p2
                        count += 1
                schuetzen.append({
                    'vereinsmitglied_id': vm_id,
                    'name': data['name'],
                    'rueckennummer': data['rueckennummer'],
                    'passen': passen_list,
                    'schnitt': round(total / (count * 2), 2) if count else None,
                })

            mannschaft_name = None
            if match.mannschaft:
                mannschaft_name = f'{match.mannschaft.verein.name} {match.mannschaft.nummer}'

            saetze = [_calc_satz_summe(match, i, {match.id: passen}) for i in range(1, 6)]

            return {
                'mannschaft_id': match.mannschaft_id,
                'mannschaft_name': mannschaft_name,
                'scheibennummer': match.scheibennummer,
                'satzpunkte': match.satzpunkte,
                'matchpunkte': match.matchpunkte,
                'saetze': saetze,
                'strafpunkte': [
                    match.strafpunkte_satz1 or 0,
                    match.strafpunkte_satz2 or 0,
                    match.strafpunkte_satz3 or 0,
                    match.strafpunkte_satz4 or 0,
                    match.strafpunkte_satz5 or 0,
                ],
                'schuetzen': schuetzen,
            }

        return {
            'match_id': heim.id,
            'nr': heim.nr,
            'begegnung': heim.begegnung,
            'wettkampftag_id': wt.id,
            'wettkampftag_tag': wt.tag,
            'datum': wt.datum,
            'liga_id': liga.id,
            'liga_name': liga.name,
            'heim': _build_team(heim),
            'gast': _build_team(gast),
        }

    @route.get('/wettkampftage/{wettkampftag_id}/druckdaten/ergebnisliste', response=list[dict[str, Any]])
    def get_ergebnisliste_druckdaten(self, request, wettkampftag_id: int):
        """PDFme-Merge-Daten für die öffentliche Ergebnisliste. Bleibt bewusst ein eigener
        öffentlicher Endpoint (nicht der authentifizierte `DruckdatenScaffoldController`) —
        die Ergebnisliste ist das einzige Dokument, das ohne Login abrufbar sein muss (Issue
        #80, WP7). Gleiches Phase-Gating wie zuvor: nur während/nach dem Wettkampftag."""
        from ninja.errors import HttpError
        from .api.druckvorlage import _ergebnisliste_druckdaten
        wt = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung__liga'), id=wettkampftag_id)
        if wt.veranstaltung.phase not in (Veranstaltung.Phase.LAUFEND, Veranstaltung.Phase.ABGESCHLOSSEN):
            raise HttpError(404, 'Not found')
        return _ergebnisliste_druckdaten(wt)

    @route.get('/druckvorlagen/ergebnisliste/standard', response=dict[str, Any])
    def get_ergebnisliste_standard_vorlage(self, request):
        """Liefert die geseedete Standard-Vorlage für die öffentliche Ergebnisliste. Anonyme
        Besucher haben keine eigenen Vorlagen und keine Auswahl-UI — es gibt nur diese eine."""
        from .models import DruckVorlage
        vorlage = get_object_or_404(
            DruckVorlage, dokument_typ='ergebnisliste', ist_standard=True,
        )
        return vorlage.template_json

    # ── Verein-Statistiken ────────────────────────────────────────────────────

    @route.get('/regionen', response=list[PublicRegionSchema])
    def list_regionen_public(self, request):
        from vereinsverwaltung.models import Region
        return [
            {'id': r.id, 'name': r.region_name, 'kuerzel': r.region_kuerzel,
             'parent_id': r.region_uebergeordnet_id,
             'logo_url': r.logo.url if r.logo else None}
            for r in Region.objects.all()
        ]

    @route.get('/vereine', response=list[PublicVereinListSchema])
    def list_vereine_public(self, request):
        from vereinsverwaltung.models import Verein
        return [
            {'id': v.id, 'name': v.name, 'region': v.region.region_name,
             'region_id': v.region_id, 'logo_url': v.logo.url if v.logo else None}
            for v in Verein.objects.select_related('region').all()
        ]

    @route.get('/vereine/{verein_id}', response=PublicVereinDetailSchema)
    def get_verein_public(self, request, verein_id: int):
        from vereinsverwaltung.models import Verein
        v = get_object_or_404(
            Verein.objects.select_related('region').prefetch_related(
                'mannschaften__veranstaltung__liga'
            ),
            id=verein_id,
        )
        mannschaften = [
            {
                'id': m.id,
                'nummer': m.nummer,
                'veranstaltung': {
                    'id': m.veranstaltung.id,
                    'liga_name': m.veranstaltung.liga.name,
                    'saison': f'{m.veranstaltung.sportjahr}/{m.veranstaltung.sportjahr + 1}',
                },
            }
            for m in v.mannschaften.all()
            if m.veranstaltung_id is not None
        ]
        return {
            'id': v.id,
            'name': v.name,
            'region': v.region.region_name,
            'region_id': v.region_id,
            'logo_url': v.logo.url if v.logo else None,
            'website': v.website,
            'description': v.description,
            'email': v.email,
            'gegruendet': v.gegruendet,
            'mannschaften': mannschaften,
        }

    @route.get('/mannschaften/{mannschaft_id}', response=PublicMannschaftDetailSchema)
    def get_mannschaft_public(self, request, mannschaft_id: int):
        m = get_object_or_404(
            Mannschaft.objects.select_related(
                'verein', 'veranstaltung__liga'
            ).prefetch_related('mitglieder__vereinsmitglied'),
            id=mannschaft_id,
        )
        veranstaltung = None
        if m.veranstaltung:
            veranstaltung = {
                'id': m.veranstaltung.id,
                'liga_name': m.veranstaltung.liga.name,
                'saison': f'{m.veranstaltung.sportjahr}/{m.veranstaltung.sportjahr + 1}',
            }
        mitglieder = [
            {
                'id': mm.vereinsmitglied.id,
                'vorname': mm.vereinsmitglied.vorname,
                'nachname': mm.vereinsmitglied.nachname,
                'rueckennummer': mm.rueckennummer,
            }
            for mm in m.mitglieder.all()
        ]
        return {
            'id': m.id,
            'name': str(m),
            'nummer': m.nummer,
            'beschreibung': m.beschreibung,
            'foto_url': m.foto.url if m.foto else None,
            'verein': {'id': m.verein.id, 'name': m.verein.name},
            'veranstaltung': veranstaltung,
            'mitglieder': mitglieder,
        }

    @route.get('/vereine/{verein_id}/schuetzen-schnitt', response=VereinSchuetzenSchnittResponseSchema)
    def get_verein_schuetzen_schnitt(self, request, verein_id: int):
        from django.db.models import Sum, Count, F
        from vereinsverwaltung.models import Verein
        get_object_or_404(Verein, id=verein_id)

        rows = list(
            Passe.objects
            .filter(
                mannschaftsmitglied__vereinsmitglied__verein_id=verein_id,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
                match__wettkampftag__veranstaltung__phase__in=[2, 3],
            )
            .values(
                vm_id=F('mannschaftsmitglied__vereinsmitglied_id'),
                vorname=F('mannschaftsmitglied__vereinsmitglied__vorname'),
                nachname=F('mannschaftsmitglied__vereinsmitglied__nachname'),
                disziplin=F('match__wettkampftag__veranstaltung__liga__disziplin__name'),
                sportjahr=F('match__wettkampftag__veranstaltung__sportjahr'),
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                cnt=Count('id'),
            )
            .order_by('nachname', 'vorname', 'disziplin', 'sportjahr')
        )

        by_vm_disziplin: dict = {}
        all_sportjahre: set = set()
        for row in rows:
            sj = row['sportjahr']
            if sj is None:
                continue
            all_sportjahre.add(sj)
            schnitt = round(row['total'] / (row['cnt'] * 2), 2)
            key = (row['vm_id'], row['disziplin'])
            if key not in by_vm_disziplin:
                by_vm_disziplin[key] = {
                    'vereinsmitglied_id': row['vm_id'],
                    'name': f"{row['vorname']} {row['nachname']}",
                    'disziplin_name': row['disziplin'],
                    'schnitte': {},
                }
            by_vm_disziplin[key]['schnitte'][sj] = schnitt

        return {
            'sportjahre': sorted(all_sportjahre),
            'schuetzen': sorted(
                by_vm_disziplin.values(), key=lambda s: (s['name'], s['disziplin_name'])
            ),
        }

    @route.get('/vereine/{verein_id}/tabellenverlauf', response=list[VereinTabellenverlaufLigaSchema])
    def get_verein_tabellenverlauf(self, request, verein_id: int):
        from vereinsverwaltung.models import Verein
        get_object_or_404(Verein, id=verein_id)

        mannschaften = list(
            Mannschaft.objects
            .filter(
                verein_id=verein_id,
                veranstaltung__isnull=False,
                veranstaltung__phase__in=[2, 3],
            )
            .select_related('veranstaltung__liga')
            .order_by('veranstaltung__liga_id', 'veranstaltung__sportjahr')
        )

        # Wettkampftage mit mindestens einem gewerteten Match
        wtage_with_results = set(
            Match.objects
            .filter(
                wettkampftag__veranstaltung__mannschaften__verein_id=verein_id,
                wettkampftag__veranstaltung__phase__in=[2, 3],
                matchpunkte__isnull=False,
            )
            .values_list('wettkampftag_id', flat=True)
            .distinct()
        )

        by_liga: dict = {}
        for m in mannschaften:
            va = m.veranstaltung
            liga = va.liga
            liga_id = liga.id

            if liga_id not in by_liga:
                by_liga[liga_id] = {'liga_id': liga_id, 'liga_name': liga.name, 'serien': {}}

            sj = va.sportjahr
            wtage = list(
                Wettkampftag.objects
                .filter(veranstaltung=va, id__in=wtage_with_results)
                .order_by('tag')
            )

            punkte = []
            for wt in wtage:
                tabelle = _get_tabelle(va, before_tag=wt.tag + 1)
                for entry in tabelle:
                    if entry['verein_id'] == verein_id:
                        punkte.append({'tag': wt.tag, 'platz': entry['position']})
                        break

            if punkte:
                by_liga[liga_id]['serien'][sj] = {
                    'sportjahr': sj,
                    'label': f'{sj}/{sj + 1}',
                    'punkte': punkte,
                }

        result = []
        for liga_data in by_liga.values():
            serien = sorted(liga_data['serien'].values(), key=lambda s: s['sportjahr'])
            if serien:
                result.append({
                    'liga_id': liga_data['liga_id'],
                    'liga_name': liga_data['liga_name'],
                    'serien': serien,
                })
        return result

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
                'match_id': heim.id,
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

    @route.get('/schuetzen/{mitglied_id}', response=PublicSchuetzeDetailSchema, auth=None)
    def get_schuetze_public(self, request, mitglied_id: int):
        from django.db.models import Sum, Count, F
        from vereinsverwaltung.models import Vereinsmitglied

        mitglied = get_object_or_404(
            Vereinsmitglied.objects.select_related('verein'),
            id=mitglied_id,
        )

        passen_agg = (
            Passe.objects
            .filter(
                mannschaftsmitglied__vereinsmitglied=mitglied,
                ringzahl_pfeil1__isnull=False,
                ringzahl_pfeil2__isnull=False,
            )
            .values(
                'match__wettkampftag__veranstaltung__id',
                'match__wettkampftag__veranstaltung__sportjahr',
                'match__wettkampftag__veranstaltung__liga__name',
            )
            .annotate(
                total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
                count=Count('id'),
            )
            .order_by('-match__wettkampftag__veranstaltung__sportjahr')
        )

        statistiken = []
        for row in passen_agg:
            sportjahr = row['match__wettkampftag__veranstaltung__sportjahr']
            total = row['total']
            count = row['count']
            statistiken.append({
                'veranstaltung_id': row['match__wettkampftag__veranstaltung__id'],
                'liga_name': row['match__wettkampftag__veranstaltung__liga__name'],
                'saison': f'{sportjahr}/{sportjahr + 1}',
                'schnitt': round(total / (count * 2), 2) if count else None,
            })

        return {
            'id': mitglied.id,
            'vorname': mitglied.vorname,
            'nachname': mitglied.nachname,
            'bio': mitglied.bio,
            'foto_url': request.build_absolute_uri(mitglied.foto.url) if mitglied.foto else None,
            'verein': {'id': mitglied.verein.id, 'name': mitglied.verein.name},
            'statistiken': statistiken,
        }
