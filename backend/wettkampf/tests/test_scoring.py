"""Unit-Tests für Scoring-Algorithmus, Tabelle und Spielplan-Validierung."""
import datetime

from django.test import TestCase

from tests_base import BaseAPITestCase
from wettkampf.models import (
    Disziplin, Liga, Veranstaltung, Wettkampftag, Mannschaft,
    Mannschaftsmitglied, Match, Passe,
)
from wettkampf.api import (
    _calc_und_speichere_punkte,
    _get_tabelle,
    _validate_spielplan_template,
    _is_valid_custom_spielplan,
    _SPIELPLAENE,
    SpielplanTemplateRow,
)
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied


class ScoringSetup(BaseAPITestCase):
    """Erstellt vollständige Wettkampf-Fixture für Scoring-Tests."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.v1 = self.make_verein(region=self.region, name='V1', identifier='v1')
        self.v2 = self.make_verein(region=self.region, name='V2', identifier='v2')
        self.liga = self.make_liga(region=self.region)
        self.ligaleiter = self.make_staff('ll_scoring')
        self.veranstaltung = Veranstaltung.objects.create(
            name='Liga 2025',
            sportjahr=2025,
            liga=self.liga,
            ligaleiter=self.ligaleiter,
            meldedeadline=datetime.date(2025, 6, 1),
            groesse=4,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        self.wtag = Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung,
            tag=1,
            datum=datetime.date(2025, 9, 1),
        )
        self.m_home = Mannschaft.objects.create(verein=self.v1, sportjahr=2025, nummer=1, veranstaltung=self.veranstaltung)
        self.m_away = Mannschaft.objects.create(verein=self.v2, sportjahr=2025, nummer=1, veranstaltung=self.veranstaltung)

        vm1 = Vereinsmitglied.objects.create(
            vorname='A', nachname='Home', geburtsdatum=datetime.date(1990, 1, 1),
            nationalitaet='DE', mitgliedsnummer='H001', verein=self.v1, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        vm2 = Vereinsmitglied.objects.create(
            vorname='B', nachname='Away', geburtsdatum=datetime.date(1990, 1, 1),
            nationalitaet='DE', mitgliedsnummer='A001', verein=self.v2, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.mm_home = Mannschaftsmitglied.objects.create(mannschaft=self.m_home, vereinsmitglied=vm1, rueckennummer=1)
        self.mm_away = Mannschaftsmitglied.objects.create(mannschaft=self.m_away, vereinsmitglied=vm2, rueckennummer=1)

        self.match_home = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.m_home, scheibennummer=1,
        )
        self.match_away = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.m_away, scheibennummer=2,
        )

    def _add_passe(self, match, mm, lfd_nr, p1, p2):
        Passe.objects.create(
            match=match, mannschaftsmitglied=mm, lfd_nr=lfd_nr,
            ringzahl_pfeil1=p1, ringzahl_pfeil2=p2,
        )


class AvgSetScoreTests(ScoringSetup):
    """Tests für die Durchschnittliche Satzhöhe (Ø Satz) in der Tabelle (Issue #27)."""

    def test_avg_set_score_berechnet_durchschnitt(self):
        # Heim-Mannschaft schießt vier Sätze mit Ringzahlsummen 50, 60, 55, 52 und gewinnt
        # jeden davon klar gegen die Gast-Mannschaft → Begegnung wird gewertet (matchpunkte gesetzt).
        satzwerte = [50, 60, 55, 52]
        for satz, summe in enumerate(satzwerte, start=1):
            self._add_passe(self.match_home, self.mm_home, satz, summe // 2, summe - summe // 2)
            self._add_passe(self.match_away, self.mm_away, satz, 5, 5)
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        tabelle = _get_tabelle(self.veranstaltung)
        entry = next(t for t in tabelle if t['mannschaft_id'] == self.m_home.id)
        self.assertEqual(entry['avg_set_score'], 54.25)

    def test_avg_set_score_ignoriert_unvollstaendige_saetze(self):
        # Satz 1 vollständig (Summe 50), Satz 2 hat nur einen Pfeilwert → wird ignoriert.
        # Sätze 3+4 vollständig und klar gewonnen, damit die Begegnung gewertet wird.
        self._add_passe(self.match_home, self.mm_home, 1, 25, 25)
        Passe.objects.create(
            match=self.match_home, mannschaftsmitglied=self.mm_home, lfd_nr=2,
            ringzahl_pfeil1=10, ringzahl_pfeil2=None,
        )
        for satz in (1, 3, 4):
            self._add_passe(self.match_away, self.mm_away, satz, 5, 5)
        self._add_passe(self.match_home, self.mm_home, 3, 25, 25)
        self._add_passe(self.match_home, self.mm_home, 4, 25, 25)
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        tabelle = _get_tabelle(self.veranstaltung)
        entry = next(t for t in tabelle if t['mannschaft_id'] == self.m_home.id)
        self.assertEqual(entry['avg_set_score'], 50.0)


class ScoringHomeWinsTests(ScoringSetup):
    """Home gewinnt alle 5 Sätze → Matchpunkte 2:0."""

    def test_home_wins_all_saetze(self):
        for satz in range(1, 6):
            self._add_passe(self.match_home, self.mm_home, satz, 10, 10)  # 20 Ringe
            self._add_passe(self.match_away, self.mm_away, satz, 5, 5)   # 10 Ringe
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        self.match_away.refresh_from_db()
        self.assertEqual(self.match_home.satzpunkte, 10)   # 5 × 2
        self.assertEqual(self.match_away.satzpunkte, 0)
        self.assertEqual(self.match_home.matchpunkte, 2)
        self.assertEqual(self.match_away.matchpunkte, 0)


class ScoringAwayWinsTests(ScoringSetup):
    """Away gewinnt alle 5 Sätze → Matchpunkte 0:2."""

    def test_away_wins_all_saetze(self):
        for satz in range(1, 6):
            self._add_passe(self.match_home, self.mm_home, satz, 3, 3)   # 6 Ringe
            self._add_passe(self.match_away, self.mm_away, satz, 9, 9)   # 18 Ringe
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        self.match_away.refresh_from_db()
        self.assertEqual(self.match_home.matchpunkte, 0)
        self.assertEqual(self.match_away.matchpunkte, 2)


class ScoringDrawTests(ScoringSetup):
    """5:5 Satzpunkte → Matchpunkte 1:1."""

    def test_draw_5_to_5(self):
        for satz in range(1, 4):  # 3 Sätze home, 2 away
            self._add_passe(self.match_home, self.mm_home, satz, 10, 10)
            self._add_passe(self.match_away, self.mm_away, satz, 5, 5)
        for satz in range(4, 6):
            self._add_passe(self.match_home, self.mm_home, satz, 5, 5)
            self._add_passe(self.match_away, self.mm_away, satz, 10, 10)
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        self.match_away.refresh_from_db()
        self.assertEqual(self.match_home.satzpunkte, 6)
        self.assertEqual(self.match_away.satzpunkte, 4)
        # 6 SP genügt für Matchsieg
        self.assertEqual(self.match_home.matchpunkte, 2)

    def test_perfect_draw_5_5_satzpunkte(self):
        # 2 home, 2 away, 1 unentschieden-Satz (beide 10 Ringe)
        for satz in [1, 2]:
            self._add_passe(self.match_home, self.mm_home, satz, 10, 10)
            self._add_passe(self.match_away, self.mm_away, satz, 5, 5)
        for satz in [3, 4]:
            self._add_passe(self.match_home, self.mm_home, satz, 5, 5)
            self._add_passe(self.match_away, self.mm_away, satz, 10, 10)
        self._add_passe(self.match_home, self.mm_home, 5, 8, 8)  # 16
        self._add_passe(self.match_away, self.mm_away, 5, 8, 8)  # 16 – Unentschieden → je 1 SP
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        self.match_away.refresh_from_db()
        # 2+2 home-Sätze × 2 SP + 1 Unentschieden = 4+1 = 5
        self.assertEqual(self.match_home.satzpunkte, 5)
        self.assertEqual(self.match_away.satzpunkte, 5)
        self.assertEqual(self.match_home.matchpunkte, 1)
        self.assertEqual(self.match_away.matchpunkte, 1)


class ScoringIncompleteTests(ScoringSetup):
    """Unvollständige Daten → matchpunkte bleibt None."""

    def test_no_passen_no_score(self):
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        self.assertIsNone(self.match_home.matchpunkte)
        self.assertIsNone(self.match_away.matchpunkte)

    def test_partial_passen_no_score(self):
        self._add_passe(self.match_home, self.mm_home, 1, 10, None)  # Pfeil 2 fehlt
        self._add_passe(self.match_away, self.mm_away, 1, 8, 8)
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        self.assertIsNone(self.match_home.matchpunkte)


class ScoringStrafpunkteTests(ScoringSetup):
    """Strafpunkte werden von der Ringzahl abgezogen."""

    def test_strafpunkte_reduce_saetzsumsme(self):
        self._add_passe(self.match_home, self.mm_home, 1, 10, 10)  # 20 – 5 = 15
        self._add_passe(self.match_away, self.mm_away, 1, 8, 8)    # 16
        self.match_home.strafpunkte_satz1 = 5
        self.match_home.save()
        _calc_und_speichere_punkte(self.match_home, self.match_away)
        self.match_home.refresh_from_db()
        # Away gewinnt Satz 1 (16 > 15)
        self.assertEqual(self.match_away.satzpunkte, 2)


class TabelleTests(BaseAPITestCase):
    """Tests für die Tabellenberechnung."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        vereine = [self.make_verein(region=self.region, name=f'TV{i}', identifier=f'tv{i}') for i in range(1, 5)]
        self.liga = self.make_liga(region=self.region)
        self.ligaleiter = self.make_staff('ll_tabelle')
        self.veranstaltung = Veranstaltung.objects.create(
            name='Liga', sportjahr=2025, liga=self.liga, ligaleiter=self.ligaleiter,
            meldedeadline=datetime.date(2025, 6, 1), groesse=4,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        self.wtag = Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1, datum=datetime.date(2025, 9, 1),
        )
        self.mannschaften = [
            Mannschaft.objects.create(verein=v, sportjahr=2025, nummer=1, veranstaltung=self.veranstaltung)
            for v in vereine
        ]

    def _create_match_pair(self, m_home, m_away, sp_home, sp_away, mp_home, mp_away):
        mh = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=len(Match.objects.all()) // 2 + 1,
            mannschaft=m_home, scheibennummer=1,
            satzpunkte=sp_home, matchpunkte=mp_home,
        )
        ma = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=mh.begegnung,
            mannschaft=m_away, scheibennummer=2,
            satzpunkte=sp_away, matchpunkte=mp_away,
        )
        return mh, ma

    def test_empty_tabelle_has_all_teams(self):
        tabelle = _get_tabelle(self.veranstaltung)
        self.assertEqual(len(tabelle), 4)

    def test_tabelle_sorted_by_matchpunkte(self):
        m0, m1, m2, m3 = self.mannschaften
        # m0 gewinnt 2:0, m1 verliert
        Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=m0, scheibennummer=1, satzpunkte=8, matchpunkte=2,
        )
        Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=m1, scheibennummer=2, satzpunkte=2, matchpunkte=0,
        )
        tabelle = _get_tabelle(self.veranstaltung)
        winner = next(t for t in tabelle if t['mannschaft_id'] == m0.id)
        loser = next(t for t in tabelle if t['mannschaft_id'] == m1.id)
        self.assertLess(winner['position'], loser['position'])

    def test_tabelle_before_tag_filter(self):
        wtag2 = Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=2, datum=datetime.date(2025, 10, 1),
        )
        m0, m1 = self.mannschaften[0], self.mannschaften[1]
        Match.objects.create(
            wettkampftag=wtag2, nr=1, begegnung=1,
            mannschaft=m0, scheibennummer=1, satzpunkte=8, matchpunkte=2,
        )
        Match.objects.create(
            wettkampftag=wtag2, nr=1, begegnung=1,
            mannschaft=m1, scheibennummer=2, satzpunkte=2, matchpunkte=0,
        )
        # before_tag=2 → Tag 2 soll ausgeschlossen sein
        tabelle = _get_tabelle(self.veranstaltung, before_tag=2)
        m0_entry = next(t for t in tabelle if t['mannschaft_id'] == m0.id)
        self.assertEqual(m0_entry['matchpunkte'], 0)

    def test_avg_set_score_none_ohne_passen(self):
        m0, m1 = self.mannschaften[0], self.mannschaften[1]
        Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=m0, scheibennummer=1, satzpunkte=8, matchpunkte=2,
        )
        Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=m1, scheibennummer=2, satzpunkte=2, matchpunkte=0,
        )
        tabelle = _get_tabelle(self.veranstaltung)
        m0_entry = next(t for t in tabelle if t['mannschaft_id'] == m0.id)
        self.assertIsNone(m0_entry['avg_set_score'])


class SpielplanTemplateValidationTests(TestCase):
    """Tests für _validate_spielplan_template."""

    def _rows(self, groesse):
        return [SpielplanTemplateRow(nr=r[0], beg=r[1], home=r[2], away=r[3])
                for r in _SPIELPLAENE[groesse]]

    def test_valid_template_4er(self):
        rows = self._rows(4)
        _validate_spielplan_template(rows, 4)  # kein Fehler

    def test_valid_template_6er(self):
        rows = self._rows(6)
        _validate_spielplan_template(rows, 6)

    def test_valid_template_8er(self):
        rows = self._rows(8)
        _validate_spielplan_template(rows, 8)

    def test_invalid_groesse(self):
        from ninja.errors import HttpError
        with self.assertRaises(HttpError) as ctx:
            _validate_spielplan_template([], 5)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_wrong_structure(self):
        from ninja.errors import HttpError
        rows = self._rows(4)
        # Eine Zeile weglassen → Structure stimmt nicht
        rows_wrong = rows[:-1]
        with self.assertRaises(HttpError):
            _validate_spielplan_template(rows_wrong, 4)

    def test_home_equals_away(self):
        from ninja.errors import HttpError
        rows = self._rows(4)
        # Erste Zeile: home = away setzen
        bad = SpielplanTemplateRow(nr=rows[0].nr, beg=rows[0].beg, home=1, away=1)
        rows_bad = [bad] + rows[1:]
        with self.assertRaises(HttpError):
            _validate_spielplan_template(rows_bad, 4)

    def test_out_of_range_position(self):
        from ninja.errors import HttpError
        rows = self._rows(4)
        bad = SpielplanTemplateRow(nr=rows[0].nr, beg=rows[0].beg, home=5, away=rows[0].away)  # 5 > groesse=4
        rows_bad = [bad] + rows[1:]
        with self.assertRaises(HttpError):
            _validate_spielplan_template(rows_bad, 4)

    def test_duplicate_position_in_round(self):
        from ninja.errors import HttpError
        rows = list(self._rows(4))
        # In Runde 1: Beide Begegnungen so setzen, dass Position 1 zweimal vorkommt
        rows_copy = []
        for r in rows:
            if r.nr == 1 and r.beg == 1:
                rows_copy.append(SpielplanTemplateRow(nr=r.nr, beg=r.beg, home=1, away=2))
            elif r.nr == 1 and r.beg == 2:
                rows_copy.append(SpielplanTemplateRow(nr=r.nr, beg=r.beg, home=1, away=3))  # 1 doppelt
            else:
                rows_copy.append(r)
        with self.assertRaises(HttpError):
            _validate_spielplan_template(rows_copy, 4)


class IsValidCustomSpielplanTests(TestCase):
    """Tests für _is_valid_custom_spielplan."""

    def _make_veranstaltung(self, groesse=4, custom=None):
        from unittest.mock import MagicMock
        v = MagicMock()
        v.groesse = groesse
        v.custom_spielplan = custom
        return v

    def test_none_returns_false(self):
        v = self._make_veranstaltung(custom=None)
        self.assertFalse(_is_valid_custom_spielplan(v))

    def test_matching_structure_returns_true(self):
        custom = [[r[0], r[1], r[2], r[3]] for r in _SPIELPLAENE[4]]
        v = self._make_veranstaltung(groesse=4, custom=custom)
        self.assertTrue(_is_valid_custom_spielplan(v))

    def test_wrong_groesse_returns_false(self):
        # Custom hat 4er-Struktur, aber Veranstaltung ist 6er
        custom = [[r[0], r[1], r[2], r[3]] for r in _SPIELPLAENE[4]]
        v = self._make_veranstaltung(groesse=6, custom=custom)
        self.assertFalse(_is_valid_custom_spielplan(v))
