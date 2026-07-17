"""Test für die korrekte Setzliste/Bracket-Zuordnung im 8er-KO.

Standard-Setzlogik: Sieger VF-Begegnung 1 (Pos 1 vs 8) trifft im Halbfinale
auf Sieger VF-Begegnung 4 (Pos 4 vs 5), und Sieger VF-Begegnung 2 (Pos 2 vs 7)
auf Sieger VF-Begegnung 3 (Pos 3 vs 6) — nicht "Beg1 vs Beg2" / "Beg3 vs Beg4".
"""
from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match


class KOBracketSeedingTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga(
            'Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, ligaleiter=self.staff, groesse=8, phase=2
        )
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)

        for i in range(8):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_hf1_parents_are_vf_begegnung_1_und_4(self):
        """HF-Begegnung 1 (Sieger VF1 vs Sieger VF4)."""
        hf1 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=1)
        for m in hf1:
            self.assertEqual(m.bracket_parent_home.begegnung, 1)
            self.assertEqual(m.bracket_parent_away.begegnung, 4)

    def test_hf2_parents_are_vf_begegnung_2_und_3(self):
        """HF-Begegnung 2 (Sieger VF2 vs Sieger VF3)."""
        hf2 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=2)
        for m in hf2:
            self.assertEqual(m.bracket_parent_home.begegnung, 2)
            self.assertEqual(m.bracket_parent_away.begegnung, 3)
