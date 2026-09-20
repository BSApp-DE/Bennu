"""Tests für Issue #62: Wettkampfklasse (Disziplin) bei Poolmannschaft-Meldung."""
from tests_base import BaseAPITestCase

MANNSCHAFTEN_URL = '/api/mannschaften'


class MannschaftDisziplinTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.verein = self.make_verein()
        self.disziplin_recurve = self.make_disziplin('Recurve')
        self.disziplin_compound = self.make_disziplin('Compound')

    def test_create_ohne_disziplin_id_ist_pflichtfeld(self):
        r = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 422)

    def test_create_mit_unbekannter_disziplin_id_404(self):
        r = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': 999999},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 404)

    def test_create_setzt_disziplin(self):
        r = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': self.disziplin_recurve.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['disziplin_id'], self.disziplin_recurve.id)
        self.assertEqual(data['disziplin_name'], 'Recurve')

    def test_assign_mit_passender_disziplin_ok(self):
        liga = self.make_liga(disziplin=self.disziplin_recurve)
        veranstaltung = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025, groesse=4)
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025, disziplin=self.disziplin_recurve)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{m.id}/assign',
            {'veranstaltung_id': veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual(m.veranstaltung_id, veranstaltung.id)

    def test_assign_mit_abweichender_disziplin_409(self):
        liga = self.make_liga(disziplin=self.disziplin_compound)
        veranstaltung = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025, groesse=4)
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025, disziplin=self.disziplin_recurve)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{m.id}/assign',
            {'veranstaltung_id': veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)
        m.refresh_from_db()
        self.assertIsNone(m.veranstaltung_id)

    def test_assign_ohne_gesetzte_disziplin_bleibt_moeglich(self):
        """Historische Mannschaften ohne Disziplin (disziplin=None) — Zuordnung bleibt uneingeschränkt."""
        liga = self.make_liga(disziplin=self.disziplin_compound)
        veranstaltung = self.make_veranstaltung(liga=liga, ligaleiter=self.staff, sportjahr=2025, groesse=4)
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{m.id}/assign',
            {'veranstaltung_id': veranstaltung.id},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)

    def test_renumber_gruppiert_pool_mannschaften_nach_eigener_disziplin(self):
        # Zwei Recurve-Pool-Mannschaften nummerieren fortlaufend 1, 2 — die dazwischen
        # angelegte Compound-Mannschaft bildet ihre eigene, unabhängige Gruppe (Nummer 1).
        r1 = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': self.disziplin_recurve.id},
            user=self.staff,
        )
        r_compound = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': self.disziplin_compound.id},
            user=self.staff,
        )
        r2 = self.post_json(
            MANNSCHAFTEN_URL,
            {'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': self.disziplin_recurve.id},
            user=self.staff,
        )
        self.assertEqual(r1.json()['nummer'], 1)
        self.assertEqual(r_compound.json()['nummer'], 1)
        # Nummern werden nach jeder Erstellung neu vergeben — r1 erneut abrufen
        r1_reload = self.get(f"{MANNSCHAFTEN_URL}/{r1.json()['id']}", user=self.staff)
        self.assertEqual(r1_reload.json()['nummer'], 1)
        self.assertEqual(r2.json()['nummer'], 2)

    def test_pool_liste_bei_veranstaltung_filtert_nach_disziplin(self):
        """GET /api/mannschaften?pool=true&veranstaltung_id=... zeigt nur zur Liga-Disziplin
        passende (oder historisch undefinierte) Pool-Mannschaften — Issue #62 Folgeanforderung
        für 'Aus Pool einschreiben'."""
        liga_recurve = self.make_liga(region=self.verein.region, disziplin=self.disziplin_recurve)
        veranstaltung = self.make_veranstaltung(liga=liga_recurve, ligaleiter=self.staff, sportjahr=2025)
        m_passend = self.make_mannschaft(verein=self.verein, sportjahr=2025, disziplin=self.disziplin_recurve)
        m_fremd = self.make_mannschaft(verein=self.verein, sportjahr=2025, disziplin=self.disziplin_compound)
        m_historisch = self.make_mannschaft(verein=self.verein, sportjahr=2025)

        r = self.get(
            MANNSCHAFTEN_URL, user=self.staff, pool='true', veranstaltung_id=veranstaltung.id, sportjahr=2025
        )
        self.assertEqual(r.status_code, 200)
        ids = {m['id'] for m in r.json()}
        self.assertIn(m_passend.id, ids)
        self.assertIn(m_historisch.id, ids)
        self.assertNotIn(m_fremd.id, ids)
