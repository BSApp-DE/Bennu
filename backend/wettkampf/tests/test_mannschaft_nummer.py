"""Tests für manuell fixierbare, disziplin-abhängige Mannschaftsnummern (Issue #34)."""
from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung

MANNSCHAFTEN_URL = '/api/mannschaften'


class MannschaftNummerTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.verein = self.make_verein()

    def test_renumber_ist_disziplin_abhaengig(self):
        disziplin_a = self.make_disziplin(name='Recurve')
        disziplin_b = self.make_disziplin(name='Compound')
        liga_a = self.make_liga(name='Liga A', disziplin=disziplin_a)
        liga_b = self.make_liga(name='Liga B', disziplin=disziplin_b)
        v_a = self.make_veranstaltung(name='V-A', liga=liga_a, ligaleiter=self.staff)
        v_b = self.make_veranstaltung(name='V-B', liga=liga_b, ligaleiter=self.staff)

        m_a = self.make_mannschaft(verein=self.verein, veranstaltung=v_a, sportjahr=2025)
        m_b = self.make_mannschaft(verein=self.verein, veranstaltung=v_b, sportjahr=2025)

        m_a.refresh_from_db()
        m_b.refresh_from_db()
        # Beide Disziplinen nummerieren unabhängig voneinander ab 1
        self.assertEqual(m_a.nummer, 1)
        self.assertEqual(m_b.nummer, 1)

    def test_fixierte_nummer_darf_doppelt_vergeben_werden(self):
        disziplin = self.make_disziplin()
        liga = self.make_liga(name='Liga', disziplin=disziplin)
        # zweite Veranstaltung braucht eine eigene Liga wegen unique_liga_sportjahr,
        # zählt aber zur selben Disziplin (z.B. Liga + Endkampf derselben Saison)
        liga2 = self.make_liga(name='Endkampfliga', disziplin=disziplin)
        v1 = self.make_veranstaltung(name='Liga-Saison', liga=liga, ligaleiter=self.staff, sportjahr=2025)
        v2 = self.make_veranstaltung(name='Endkampf', liga=liga2, ligaleiter=self.staff, sportjahr=2025)

        m1 = self.make_mannschaft(verein=self.verein, veranstaltung=v1, sportjahr=2025)
        m2 = self.make_mannschaft(verein=self.verein, veranstaltung=v2, sportjahr=2025)

        r = self.patch_json(f'{MANNSCHAFTEN_URL}/{m1.id}', {'nummer': 7}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['nummer'], 7)
        self.assertTrue(r.json()['nummer_fixiert'])

        r2 = self.patch_json(f'{MANNSCHAFTEN_URL}/{m2.id}', {'nummer': 7}, user=self.staff)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()['nummer'], 7)
        self.assertTrue(r2.json()['nummer_doppelt'])

        r3 = self.get(f'{MANNSCHAFTEN_URL}/{m1.id}', user=self.staff)
        self.assertTrue(r3.json()['nummer_doppelt'])

    def test_fixierte_nummer_bleibt_bei_renumber_stabil(self):
        liga = self.make_liga()
        v = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025)
        m_fix = self.make_mannschaft(verein=self.verein, veranstaltung=v, sportjahr=2025)
        r = self.patch_json(f'{MANNSCHAFTEN_URL}/{m_fix.id}', {'nummer': 5}, user=self.staff)
        self.assertEqual(r.status_code, 200)

        # weitere Mannschaft desselben Vereins anlegen und zuordnen löst _renumber() aus
        r_create = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': liga.disziplin_id},
            user=self.staff,
        )
        neue_id = r_create.json()['id']
        liga2 = self.make_liga(name='Liga2', disziplin=liga.disziplin)
        v2 = self.make_veranstaltung(name='V2', liga=liga2, ligaleiter=self.staff, sportjahr=2025)
        r_assign = self.post_json(
            f'{MANNSCHAFTEN_URL}/{neue_id}/assign', {'veranstaltung_id': v2.id}, user=self.staff
        )
        self.assertEqual(r_assign.status_code, 200)

        m_fix.refresh_from_db()
        self.assertEqual(m_fix.nummer, 5)
        self.assertTrue(m_fix.nummer_fixiert)

    def test_nummer_nicht_aenderbar_ausserhalb_phase_geplant(self):
        liga = self.make_liga()
        v = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025, phase=Veranstaltung.Phase.LAUFEND)
        m = self.make_mannschaft(verein=self.verein, veranstaltung=v, sportjahr=2025)
        r = self.patch_json(f'{MANNSCHAFTEN_URL}/{m.id}', {'nummer': 9}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_nummer_fixiert_kann_wieder_freigegeben_werden(self):
        liga = self.make_liga()
        v = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025)
        m = self.make_mannschaft(verein=self.verein, veranstaltung=v, sportjahr=2025)
        self.patch_json(f'{MANNSCHAFTEN_URL}/{m.id}', {'nummer': 5}, user=self.staff)
        r = self.patch_json(f'{MANNSCHAFTEN_URL}/{m.id}', {'nummer_fixiert': False}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['nummer_fixiert'])
        m.refresh_from_db()
        self.assertFalse(m.nummer_fixiert)

    def test_sportleiter_kann_nummer_fremder_mannschaft_nicht_aendern(self):
        sportleiter = self.make_user('sportleiter')
        self.grant(sportleiter, 'manage_own_verein', 'change_mannschaft')
        eigener_verein = self.make_verein(name='Eigener Verein', identifier='eigen1')
        eigener_verein.mitarbeiter.add(sportleiter)

        liga = self.make_liga()
        v = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025)
        fremde_mannschaft = self.make_mannschaft(verein=self.verein, veranstaltung=v, sportjahr=2025)

        r = self.patch_json(
            f'{MANNSCHAFTEN_URL}/{fremde_mannschaft.id}', {'nummer': 9}, user=sportleiter
        )
        self.assertEqual(r.status_code, 403)

    def test_nummer_muss_mindestens_eins_sein(self):
        liga = self.make_liga()
        v = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025)
        m = self.make_mannschaft(verein=self.verein, veranstaltung=v, sportjahr=2025)
        r = self.patch_json(f'{MANNSCHAFTEN_URL}/{m.id}', {'nummer': 0}, user=self.staff)
        self.assertEqual(r.status_code, 422)
