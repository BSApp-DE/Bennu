"""Tests für den Vereins-Tabellenverlauf `GET /api/public/vereine/{id}/tabellenverlauf` (Issue #103).

Die Berechnung wurde von "pro Wettkampftag die komplette Tabelle neu laden" auf "Daten je
Veranstaltung einmal laden, Stand je Tag im Speicher berechnen" umgestellt. Die Referenzimplementierung
`referenz_tabellenverlauf` unten ist eine Kopie des bisherigen Endpoints (Schleife mit `_get_tabelle` je
Tag) und lebt nur in dieser Testdatei: Der neue Endpoint muss für dieselben Daten exakt dasselbe liefern.
"""
import datetime
import random

from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Verein
from wettkampf.api import _berechne_tabelle, _get_tabelle, _lade_tabellen_daten, _SPIELPLAENE
from wettkampf.models import (
    Mannschaft, MannschaftVorteil, Mannschaftsmitglied, Match, Passe, Veranstaltung, Wettkampftag,
)

# (satzpunkte_heim, satzpunkte_gast, matchpunkte_heim, matchpunkte_gast): viele Unentschieden und
# knappe Ergebnisse, damit die Tie-Breaker (Satzdifferenz, Vorteil, direkter Vergleich, Startposition) greifen
ERGEBNISSE = [
    (6, 0, 2, 0), (6, 2, 2, 0), (6, 4, 2, 0), (5, 5, 1, 1),
    (0, 6, 0, 2), (2, 6, 0, 2), (4, 6, 0, 2), (5, 5, 1, 1),
]


def referenz_tabellenverlauf(verein_id: int) -> list[dict]:
    """Kopie des bisherigen Endpoints (vor Issue #103): `_get_tabelle` je Wettkampftag und Saison."""
    mannschaften = list(
        Mannschaft.objects
        .filter(verein_id=verein_id, veranstaltung__isnull=False, veranstaltung__phase__in=[2, 3])
        .select_related('veranstaltung__liga')
        .order_by('veranstaltung__liga_id', 'veranstaltung__sportjahr')
    )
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
        if liga.id not in by_liga:
            by_liga[liga.id] = {'league_id': liga.id, 'league_name': liga.name, 'series': {}}
        sj = va.sportjahr
        wtage = list(Wettkampftag.objects.filter(veranstaltung=va, id__in=wtage_with_results).order_by('tag'))
        punkte = []
        for wt in wtage:
            for entry in _get_tabelle(va, before_tag=wt.tag + 1):
                if entry['verein_id'] == verein_id:
                    punkte.append({'day_number': wt.tag, 'rank': entry['position']})
                    break
        if punkte:
            by_liga[liga.id]['series'][sj] = {'sport_year': sj, 'label': f'{sj}/{sj + 1}', 'points': punkte}
    result = []
    for liga_data in by_liga.values():
        serien = sorted(liga_data['series'].values(), key=lambda s: s['sport_year'])
        if serien:
            result.append({'league_id': liga_data['league_id'], 'league_name': liga_data['league_name'], 'series': serien})
    return result


class TabellenverlaufBase(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.vereine = [
            self.make_verein(region=self.region, name=f'Verein {i}', identifier=f'tvl{i}') for i in range(1, 9)
        ]

    def _url(self, verein: Verein | int) -> str:
        verein_id = verein if isinstance(verein, int) else verein.id
        return f'/api/public/vereine/{verein_id}/tabellenverlauf'

    def mache_veranstaltung(
            self, liga, sportjahr, groesse, vereine, gespielte_tage, tage=5,
            phase=Veranstaltung.Phase.LAUFEND, seed=1, vorteil_fuer=None, passen=True, startpositionen=True,
            ergebnisse=None,
    ):
        """Veranstaltung mit `groesse` Mannschaften (Liste `vereine`, Wiederholung = Zweitmannschaft),
        `tage` Wettkampftagen und Ergebnissen für die ersten `gespielte_tage` Tage (komplettes Template
        je Tag, wie `create_spielplan`)."""
        rng = random.Random(seed)
        va = self.make_veranstaltung(
            name=f'{liga.name} {sportjahr}', liga=liga, groesse=groesse, sportjahr=sportjahr, phase=phase,
        )
        nummern: dict[int, int] = {}
        teams = []
        for pos, verein in enumerate(vereine[:groesse], 1):
            nummern[verein.id] = nummern.get(verein.id, 0) + 1
            teams.append(Mannschaft.objects.create(
                verein=verein, sportjahr=sportjahr, nummer=nummern[verein.id], veranstaltung=va,
                startposition=pos if startpositionen else None,
            ))
        mitglieder = {}
        for t in teams:
            vm = self.make_mitglied(verein=t.verein, nr=f'TV{va.id}-{t.id}')
            mitglieder[t.id] = Mannschaftsmitglied.objects.create(mannschaft=t, vereinsmitglied=vm, rueckennummer=1)

        wtage = [self.make_wettkampftag(veranstaltung=va, tag=n) for n in range(1, tage + 1)]
        for wtag in wtage[:gespielte_tage]:
            for nr, begegnung, home_pos, away_pos in _SPIELPLAENE[groesse]:
                sp_h, sp_g, mp_h, mp_g = rng.choice(ergebnisse or ERGEBNISSE)
                home = Match.objects.create(
                    wettkampftag=wtag, nr=nr, begegnung=begegnung, mannschaft=teams[home_pos - 1],
                    scheibennummer=(begegnung - 1) * 2 + 1, satzpunkte=sp_h, matchpunkte=mp_h,
                )
                away = Match.objects.create(
                    wettkampftag=wtag, nr=nr, begegnung=begegnung, mannschaft=teams[away_pos - 1],
                    scheibennummer=(begegnung - 1) * 2 + 2, satzpunkte=sp_g, matchpunkte=mp_g,
                )
                if passen and rng.random() < 0.5:
                    for match in (home, away):
                        for satz in range(1, 4):
                            Passe.objects.create(
                                match=match, mannschaftsmitglied=mitglieder[match.mannschaft_id], lfd_nr=satz,
                                ringzahl_pfeil1=rng.randint(5, 10), ringzahl_pfeil2=rng.randint(5, 10),
                            )
        if vorteil_fuer is not None and gespielte_tage:
            MannschaftVorteil.objects.create(wettkampftag=wtage[gespielte_tage - 1], mannschaft=teams[vorteil_fuer])
        return va, teams


class TabellenverlaufAequivalenzTests(TabellenverlaufBase):
    """Neuer Endpoint == bisherige Berechnung, über alle Vereine der Testdaten."""

    def _pruefe_alle_vereine(self):
        pruefte = 0
        for verein in Verein.objects.all():
            erwartet = referenz_tabellenverlauf(verein.id)
            r = self.client.get(self._url(verein))
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json(), erwartet, f'Abweichung für {verein.name}')
            pruefte += bool(erwartet)
        return pruefte

    def test_mehrere_ligen_saisons_groessen_und_gleichstaende(self):
        liga_a = self.make_liga(name='Liga A', region=self.region)
        liga_b = self.make_liga(name='Liga B', region=self.region)
        v = self.vereine
        # Liga A: 8er (laufend, Vorteil auf dem letzten gespielten Tag) + Vorjahr komplett abgeschlossen
        self.mache_veranstaltung(liga_a, 2025, 8, v, gespielte_tage=3, seed=1, vorteil_fuer=2)
        self.mache_veranstaltung(liga_a, 2024, 8, v[::-1], gespielte_tage=5, seed=2,
                                 phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        # Liga B: 6er und (andere Liga) 4er-Saison mit vielen Gleichständen
        self.mache_veranstaltung(liga_b, 2025, 6, v[:6], gespielte_tage=4, seed=3, vorteil_fuer=0)
        self.mache_veranstaltung(liga_b, 2023, 4, v[2:6], gespielte_tage=5, seed=4,
                                 phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        self.assertGreater(self._pruefe_alle_vereine(), 6)

    def test_verschiedene_zufallsserien(self):
        liga = self.make_liga(name='Liga Zufall', region=self.region)
        for jahr, seed in zip(range(2019, 2025), range(10, 16)):
            self.mache_veranstaltung(liga, jahr, 4, self.vereine[seed % 4:seed % 4 + 4] or self.vereine[:4],
                                     gespielte_tage=5, seed=seed, phase=Veranstaltung.Phase.ABGESCHLOSSEN,
                                     vorteil_fuer=seed % 4)
        self.assertGreater(self._pruefe_alle_vereine(), 3)

    def test_zweitmannschaft_desselben_vereins_erster_eintrag_zaehlt(self):
        liga = self.make_liga(name='Liga Zwei', region=self.region)
        doppelt = [self.vereine[0], self.vereine[1], self.vereine[0], self.vereine[2], self.vereine[3], self.vereine[4]]
        self.mache_veranstaltung(liga, 2025, 6, doppelt, gespielte_tage=5, seed=7)
        self.assertGreater(self._pruefe_alle_vereine(), 3)

    def test_geplante_veranstaltung_wird_ausgeschlossen(self):
        liga = self.make_liga(name='Liga Geplant', region=self.region)
        self.mache_veranstaltung(liga, 2025, 4, self.vereine, gespielte_tage=3, seed=5,
                                 phase=Veranstaltung.Phase.GEPLANT)
        self.assertEqual(self.client.get(self._url(self.vereine[0])).json(), [])
        self._pruefe_alle_vereine()

    def test_tage_ohne_ergebnisse_erscheinen_nicht(self):
        liga = self.make_liga(name='Liga Teils', region=self.region)
        self.mache_veranstaltung(liga, 2025, 4, self.vereine, gespielte_tage=2, tage=5, seed=6)
        body = self.client.get(self._url(self.vereine[0])).json()
        self.assertEqual([p['day_number'] for p in body[0]['series'][0]['points']], [1, 2])
        self._pruefe_alle_vereine()


    def test_ohne_startpositionen_bei_totalem_gleichstand(self):
        # Ohne Startposition entscheidet bei vollem Gleichstand nur die Ausgangsreihenfolge der Mannschaften;
        # die geladenen Daten dürfen durch die Sortierung nicht verändert werden (sonst hinge ein Stand von
        # den vorherigen Aufrufen ab).
        liga = self.make_liga(name='Liga Ohne Start', region=self.region)
        self.mache_veranstaltung(
            liga, 2025, 6, self.vereine[:6], gespielte_tage=4, seed=3, startpositionen=False, passen=False,
            ergebnisse=[(5, 5, 1, 1)],  # jedes Match Unentschieden -> überall Gleichstand
        )
        self.assertGreater(self._pruefe_alle_vereine(), 3)


class TabelleKernAequivalenzTests(TabellenverlaufBase):
    """`_berechne_tabelle(_lade_tabellen_daten(...))` == `_get_tabelle(...)` (der Wrapper) für jeden Stand."""

    def setUp(self):
        super().setUp()
        liga = self.make_liga(name='Liga Kern', region=self.region)
        self.va, self.teams = self.mache_veranstaltung(liga, 2025, 8, self.vereine, gespielte_tage=4, seed=21,
                                                       vorteil_fuer=3)

    def test_jeder_before_tag_mit_standard_vorteil(self):
        daten = _lade_tabellen_daten(self.va)  # alle Tage auf einmal geladen
        for before_tag in [None, 1, 2, 3, 4, 5, 6, 99]:
            self.assertEqual(
                _berechne_tabelle(daten, before_tag=before_tag), _get_tabelle(self.va, before_tag=before_tag),
                f'before_tag={before_tag}',
            )

    def test_direkt_mit_before_tag_geladene_daten_liefern_dasselbe(self):
        for before_tag in (2, 4):
            daten = _lade_tabellen_daten(self.va, before_tag=before_tag)
            self.assertEqual(_berechne_tabelle(daten), _get_tabelle(self.va, before_tag=before_tag))

    def test_expliziter_vorteil_wettkampftag(self):
        wtag = Wettkampftag.objects.get(veranstaltung=self.va, tag=2)
        MannschaftVorteil.objects.create(wettkampftag=wtag, mannschaft=self.teams[5])
        daten = _lade_tabellen_daten(self.va, vorteil_wettkampftag=wtag)
        self.assertEqual(
            _berechne_tabelle(daten, before_tag=3), _get_tabelle(self.va, before_tag=3, vorteil_wettkampftag=wtag),
        )

    def test_reihenfolge_der_aufrufe_ist_egal_und_daten_bleiben_unveraendert(self):
        daten = _lade_tabellen_daten(self.va)
        reihenfolge_vorher = [m.id for m in daten.mannschaften]
        aufsteigend = [_berechne_tabelle(daten, before_tag=n) for n in range(1, 7)]
        absteigend = [_berechne_tabelle(daten, before_tag=n) for n in range(6, 0, -1)][::-1]
        self.assertEqual(aufsteigend, absteigend)
        self.assertEqual([m.id for m in daten.mannschaften], reihenfolge_vorher)

    def test_ohne_startpositionen_haengt_ein_stand_nicht_von_frueheren_aufrufen_ab(self):
        # Ohne Startposition entscheidet bei vollem Gleichstand die Ausgangsreihenfolge. Würde die Berechnung
        # die geladene Mannschaftsliste in place sortieren, bekäme ein früher Stand (z. B. Tag 1, überall
        # Gleichstand) nach einem späten Stand eine andere Reihenfolge als bei frischem Laden.
        liga = self.make_liga(name='Liga Kern 2', region=self.region)
        va, _ = self.mache_veranstaltung(liga, 2025, 8, self.vereine, gespielte_tage=5, seed=33,
                                         startpositionen=False, passen=False)
        daten = _lade_tabellen_daten(va)
        for before_tag in [1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1]:  # auf- und wieder absteigend
            self.assertEqual(
                _berechne_tabelle(daten, before_tag=before_tag), _get_tabelle(va, before_tag=before_tag),
                f'before_tag={before_tag}',
            )

    def test_berechnung_fuehrt_keine_queries_aus(self):
        daten = _lade_tabellen_daten(self.va)
        with CaptureQueriesContext(connection) as ctx:
            _berechne_tabelle(daten, before_tag=3)
        self.assertEqual(len(ctx.captured_queries), 0)


class TabellenverlaufRandfaelleTests(TabellenverlaufBase):

    def test_verein_ohne_mannschaften_leere_liste(self):
        r = self.client.get(self._url(self.vereine[0]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_veranstaltung_ohne_ergebnisse_leere_liste(self):
        liga = self.make_liga(name='Liga Leer', region=self.region)
        self.mache_veranstaltung(liga, 2025, 4, self.vereine, gespielte_tage=0)
        self.assertEqual(self.client.get(self._url(self.vereine[0])).json(), [])

    def test_unbekannter_verein_404(self):
        self.assertEqual(self.client.get(self._url(999999)).status_code, 404)

    def test_ohne_login_erreichbar(self):
        # öffentlicher Endpoint: kein 401
        self.assertNotEqual(self.client.get(self._url(self.vereine[0])).status_code, 401)

    def test_format_der_antwort(self):
        liga = self.make_liga(name='Liga Format', region=self.region)
        self.mache_veranstaltung(liga, 2025, 4, self.vereine, gespielte_tage=2, seed=9)
        body = self.client.get(self._url(self.vereine[0])).json()
        self.assertEqual(body[0]['league_name'], 'Liga Format')
        serie = body[0]['series'][0]
        self.assertEqual((serie['sport_year'], serie['label']), (2025, '2025/2026'))
        self.assertTrue(all(1 <= p['rank'] <= 4 for p in serie['points']))


class TabellenverlaufQueryTests(TabellenverlaufBase):
    """Die Query-Anzahl darf nicht mehr mit der Zahl der Wettkampftage wachsen (vorher 5 je Tag und Saison)."""

    def _queries(self, verein) -> int:
        with CaptureQueriesContext(connection) as ctx:
            r = self.client.get(self._url(verein))
        self.assertEqual(r.status_code, 200)
        return len(ctx.captured_queries)

    def test_anzahl_queries_waechst_nicht_mit_den_tagen(self):
        liga = self.make_liga(name='Liga Q', region=self.region)
        self.mache_veranstaltung(liga, 2025, 4, self.vereine, gespielte_tage=1, seed=1)
        self.mache_veranstaltung(liga, 2024, 4, self.vereine, gespielte_tage=1, seed=2,
                                 phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        wenig = self._queries(self.vereine[0])
        # mehr gespielte Tage in beiden Saisons
        for va in Veranstaltung.objects.all():
            teams = list(va.mannschaften.order_by('startposition'))
            for wtag in va.wettkampftage.filter(tag__in=[2, 3, 4, 5]):
                for nr, begegnung, hp, ap in _SPIELPLAENE[4]:
                    Match.objects.create(wettkampftag=wtag, nr=nr, begegnung=begegnung, mannschaft=teams[hp - 1],
                                         scheibennummer=(begegnung - 1) * 2 + 1, satzpunkte=6, matchpunkte=2)
                    Match.objects.create(wettkampftag=wtag, nr=nr, begegnung=begegnung, mannschaft=teams[ap - 1],
                                         scheibennummer=(begegnung - 1) * 2 + 2, satzpunkte=0, matchpunkte=0)
        viel = self._queries(self.vereine[0])
        self.assertEqual(wenig, viel)

    def test_obergrenze_4_plus_5_je_saison(self):
        liga = self.make_liga(name='Liga Q2', region=self.region)
        for i, jahr in enumerate((2025, 2024, 2023)):
            self.mache_veranstaltung(liga, jahr, 4, self.vereine, gespielte_tage=5, seed=i,
                                     phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        self.assertLessEqual(self._queries(self.vereine[0]), 4 + 5 * 3)
