"""Tests für den Urkundendruck bei KO-Ligen (Issue #118) — Platzierung aus den tatsächlichen
Finalrunden-Ergebnissen statt der für KO ungeeigneten Round-Robin-Tabelle (`_get_tabelle`)."""

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match


class UrkundeKoTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(modus=Liga.Modus.KOSYSTEM)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

    def _url(self):
        return f'/api/wettkampftage/{self.wtag.id}/druckdaten/urkunde'

    def _match(self, nr, begegnung, is_home, mannschaft, matchpunkte, vorteil_heim=None):
        # scheibennummer ist eindeutig je (wettkampftag, nr) über alle Begegnungen hinweg —
        # Begegnung 1 belegt 1/2, Begegnung 2 belegt 3/4, usw. (gerade = Gast, ungerade = Heim).
        scheibennummer = 2 * begegnung - 1 if is_home else 2 * begegnung
        satzpunkte = 6 if matchpunkte == 2 else (4 if matchpunkte == 0 else None)
        return Match.objects.create(
            wettkampftag=self.wtag, nr=nr, begegnung=begegnung, scheibennummer=scheibennummer,
            mannschaft=mannschaft, matchpunkte=matchpunkte, satzpunkte=satzpunkte,
            vorteil_heim=vorteil_heim,
        )

    def _mannschaft(self, name, nummer, startposition):
        verein = self.make_verein(name)
        return self.make_mannschaft(
            verein=verein, veranstaltung=self.veranstaltung, sportjahr=2025,
            nummer=nummer, startposition=startposition,
        )

    def test_8er_bracket_platzierung_folgt_ergebnis_nicht_startposition(self):
        # 8er-Bracket: Startpositionen bewusst irreführend vergeben — der alte Bug (Fallback auf
        # Setzlisten-Startposition in _get_tabelle) würde hier eine andere Reihenfolge liefern.
        m1 = self._mannschaft('Team1', 1, startposition=1)
        m2 = self._mannschaft('Team2', 2, startposition=2)
        m3 = self._mannschaft('Team3', 3, startposition=3)
        m4 = self._mannschaft('Team4', 4, startposition=4)
        m5 = self._mannschaft('Team5', 5, startposition=5)
        m6 = self._mannschaft('Team6', 6, startposition=6)
        m7 = self._mannschaft('Team7', 7, startposition=7)
        m8 = self._mannschaft('Team8', 8, startposition=8)

        # Viertelfinale (nr=1)
        self._match(1, 1, True, m1, 2); self._match(1, 1, False, m2, 0)  # m1 gewinnt
        self._match(1, 2, True, m3, 2); self._match(1, 2, False, m4, 0)  # m3 gewinnt
        self._match(1, 3, True, m5, 2); self._match(1, 3, False, m6, 0)  # m5 gewinnt
        self._match(1, 4, True, m7, 2); self._match(1, 4, False, m8, 0)  # m7 gewinnt

        # Halbfinale (nr=2)
        self._match(2, 1, True, m1, 0); self._match(2, 1, False, m3, 2)  # m3 gewinnt (m1 → Bronze)
        self._match(2, 2, True, m5, 2); self._match(2, 2, False, m7, 0)  # m5 gewinnt (m7 → Bronze)

        # Bronzefinale (nr=3): Verlierer der Halbfinals — Team7 gewinnt trotz höherer Startposition
        self._match(3, 1, True, m1, 0); self._match(3, 1, False, m7, 2)

        # Goldfinale (nr=4): Sieger der Halbfinals — Team5 gewinnt trotz höherer Startposition
        self._match(4, 1, True, m3, 0); self._match(4, 1, False, m5, 2)

        r = self.get(self._url(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 4)
        by_platz = {row['platzierung']: row['mannschaft_name'] for row in data}
        self.assertEqual(by_platz, {
            1: 'Team5 5',
            2: 'Team3 3',
            3: 'Team7 7',
            4: 'Team1 1',
        })
        for row in data:
            self.assertIsNone(row['matchpunkte'])
            self.assertIsNone(row['satzpunkte_netto'])

    def test_4er_bracket_platz_2_3_kollision_reproduzierbar(self):
        # 4er-Bracket: Verlierer Goldfinale und Sieger Bronzefinale haben identisches
        # Sieg/Niederlage-Muster (2 Siege, 1 Niederlage) — der klassische Fall aus Issue #118.
        m1 = self._mannschaft('Team1', 1, startposition=1)
        m2 = self._mannschaft('Team2', 2, startposition=2)
        m3 = self._mannschaft('Team3', 3, startposition=3)
        m4 = self._mannschaft('Team4', 4, startposition=4)

        # Halbfinale (nr=1)
        self._match(1, 1, True, m1, 2); self._match(1, 1, False, m2, 0)  # m1 gewinnt
        self._match(1, 2, True, m3, 2); self._match(1, 2, False, m4, 0)  # m3 gewinnt

        # Bronzefinale (nr=2): m4 (höhere Startposition) schlägt m2
        self._match(2, 1, True, m2, 0); self._match(2, 1, False, m4, 2)

        # Goldfinale (nr=3): m3 (höhere Startposition) schlägt m1
        self._match(3, 1, True, m1, 0); self._match(3, 1, False, m3, 2)

        r = self.get(self._url(), user=self.staff)
        data = r.json()
        by_platz = {row['platzierung']: row['mannschaft_name'] for row in data}
        self.assertEqual(by_platz, {
            1: 'Team3 3',
            2: 'Team1 1',
            3: 'Team4 4',
            4: 'Team2 2',
        })

    def test_unvollstaendiges_goldfinale_ergibt_400(self):
        m1 = self._mannschaft('Team1', 1, startposition=1)
        m2 = self._mannschaft('Team2', 2, startposition=2)
        m3 = self._mannschaft('Team3', 3, startposition=3)
        m4 = self._mannschaft('Team4', 4, startposition=4)

        self._match(1, 1, True, m1, 2); self._match(1, 1, False, m2, 0)
        self._match(1, 2, True, m3, 2); self._match(1, 2, False, m4, 0)
        self._match(2, 1, True, m2, 0); self._match(2, 1, False, m4, 2)
        # Goldfinale noch ohne Ergebnis
        self._match(3, 1, True, m1, None); self._match(3, 1, False, m3, None)

        r = self.get(self._url(), user=self.staff)
        self.assertEqual(r.status_code, 400)

    def test_kein_spielplan_ergibt_400(self):
        r = self.get(self._url(), user=self.staff)
        self.assertEqual(r.status_code, 400)

    def test_satzsystem_liga_unveraendert(self):
        """Regressionscheck: eine Satzsystem-Liga (Standardmodus) nutzt weiterhin _get_tabelle,
        nicht die KO-Platzierungslogik."""
        satz_liga = self.make_liga(name='Satzsystem-Liga')
        va = self.make_veranstaltung(liga=satz_liga, ligaleiter=self.staff, sportjahr=2026)
        wtag = self.make_wettkampftag(veranstaltung=va)
        verein = self.make_verein('Satz-Verein')
        mann = self.make_mannschaft(verein=verein, veranstaltung=va, sportjahr=2026)
        Match.objects.create(
            wettkampftag=wtag, nr=1, begegnung=1, scheibennummer=1, mannschaft=mann,
            matchpunkte=2, satzpunkte=6,
        )
        r = self.get(f'/api/wettkampftage/{wtag.id}/druckdaten/urkunde', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertIsNotNone(data[0]['matchpunkte'])
