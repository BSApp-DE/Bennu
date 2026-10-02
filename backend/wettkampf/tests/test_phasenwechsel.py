"""Issue #70 — Phasenwechsel: Nicht-Admins nur schrittweise vorwärts, Admins frei."""
from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung

URL = '/api/veranstaltungen'
P = Veranstaltung.Phase


class PhasenwechselTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga()
        self.ligaleiter = self.make_user('ll')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

    def _v(self, phase):
        return self.make_veranstaltung(liga=self.liga, phase=phase)

    def _patch(self, v, data, user):
        return self.patch_json(f'{URL}/{v.id}', data, user=user)

    def _assert_phase(self, v, phase):
        v.refresh_from_db()
        self.assertEqual(v.phase, phase)

    # ── Ligaleiter (Nicht-Admin): nur +1 ──────────────────────────────────────

    def test_ligaleiter_geplant_zu_laufend(self):
        v = self._v(P.GEPLANT)
        self.assertEqual(self._patch(v, {'phase': P.LAUFEND}, self.ligaleiter).status_code, 200)
        self._assert_phase(v, P.LAUFEND)

    def test_ligaleiter_laufend_zu_abgeschlossen(self):
        v = self._v(P.LAUFEND)
        self.assertEqual(self._patch(v, {'phase': P.ABGESCHLOSSEN}, self.ligaleiter).status_code, 200)
        self._assert_phase(v, P.ABGESCHLOSSEN)

    def test_ligaleiter_sprung_geplant_zu_abgeschlossen_409(self):
        v = self._v(P.GEPLANT)
        self.assertEqual(self._patch(v, {'phase': P.ABGESCHLOSSEN}, self.ligaleiter).status_code, 409)
        self._assert_phase(v, P.GEPLANT)

    def test_ligaleiter_rueckwaerts_laufend_zu_geplant_409(self):
        v = self._v(P.LAUFEND)
        self.assertEqual(self._patch(v, {'phase': P.GEPLANT}, self.ligaleiter).status_code, 409)
        self._assert_phase(v, P.LAUFEND)

    def test_ligaleiter_rueckwaerts_aus_abgeschlossen_409(self):
        v = self._v(P.ABGESCHLOSSEN)
        self.assertEqual(self._patch(v, {'phase': P.LAUFEND}, self.ligaleiter).status_code, 409)
        self._assert_phase(v, P.ABGESCHLOSSEN)

    def test_abgeschlossen_andere_felder_409_fuer_nicht_admin(self):
        v = self._v(P.ABGESCHLOSSEN)
        self.assertEqual(self._patch(v, {'name': 'Neu'}, self.ligaleiter).status_code, 409)

    def test_fehlgeschlagener_phasenwechsel_schreibt_andere_felder_nicht(self):
        v = self._v(P.GEPLANT)
        r = self._patch(v, {'name': 'Neuer Name', 'phase': P.ABGESCHLOSSEN}, self.ligaleiter)
        self.assertEqual(r.status_code, 409)
        v.refresh_from_db()
        self.assertEqual(v.name, 'Testveranstaltung')
        self.assertEqual(v.phase, P.GEPLANT)

    # ── Admin: frei ───────────────────────────────────────────────────────────

    def test_admin_sprung_geplant_zu_abgeschlossen(self):
        v = self._v(P.GEPLANT)
        self.assertEqual(self._patch(v, {'phase': P.ABGESCHLOSSEN}, self.staff).status_code, 200)
        self._assert_phase(v, P.ABGESCHLOSSEN)

    def test_admin_rueckwaerts_laufend_zu_geplant(self):
        v = self._v(P.LAUFEND)
        self.assertEqual(self._patch(v, {'phase': P.GEPLANT}, self.staff).status_code, 200)
        self._assert_phase(v, P.GEPLANT)

    def test_admin_rueckwaerts_aus_abgeschlossen(self):
        v = self._v(P.ABGESCHLOSSEN)
        self.assertEqual(self._patch(v, {'phase': P.LAUFEND}, self.staff).status_code, 200)
        self._assert_phase(v, P.LAUFEND)

    def test_admin_abgeschlossen_zu_geplant(self):
        v = self._v(P.ABGESCHLOSSEN)
        self.assertEqual(self._patch(v, {'phase': P.GEPLANT}, self.staff).status_code, 200)
        self._assert_phase(v, P.GEPLANT)

    def test_admin_abgeschlossen_andere_felder_409(self):
        v = self._v(P.ABGESCHLOSSEN)
        self.assertEqual(self._patch(v, {'name': 'Neu'}, self.staff).status_code, 409)
        v.refresh_from_db()
        self.assertEqual(v.name, 'Testveranstaltung')

    def test_admin_abgeschlossen_phase_plus_anderes_feld_409_nichts_geschrieben(self):
        v = self._v(P.ABGESCHLOSSEN)
        r = self._patch(v, {'phase': P.LAUFEND, 'name': 'Neu'}, self.staff)
        self.assertEqual(r.status_code, 409)
        v.refresh_from_db()
        self.assertEqual((v.phase, v.name), (P.ABGESCHLOSSEN, 'Testveranstaltung'))

    def test_admin_abgeschlossen_gleiche_phase_409(self):
        v = self._v(P.ABGESCHLOSSEN)
        self.assertEqual(self._patch(v, {'phase': P.ABGESCHLOSSEN}, self.staff).status_code, 409)

    def test_admin_abgeschlossen_phase_mit_explizitem_null_ist_erlaubt(self):
        v = self._v(P.ABGESCHLOSSEN)
        r = self._patch(v, {'phase': P.LAUFEND, 'name': None}, self.staff)
        self.assertEqual(r.status_code, 200)
        self._assert_phase(v, P.LAUFEND)

    # ── Gemeinsames ───────────────────────────────────────────────────────────

    def test_gleiche_phase_ist_noop(self):
        v = self._v(P.LAUFEND)
        for user in (self.ligaleiter, self.staff):
            self.assertEqual(self._patch(v, {'phase': P.LAUFEND}, user).status_code, 200)
        self._assert_phase(v, P.LAUFEND)

    def test_andere_felder_ohne_phase_unveraendert_moeglich(self):
        v = self._v(P.LAUFEND)
        self.assertEqual(self._patch(v, {'name': 'Neu'}, self.ligaleiter).status_code, 200)
        v.refresh_from_db()
        self.assertEqual(v.name, 'Neu')

    def test_ungueltige_phase_422(self):
        v = self._v(P.GEPLANT)
        for wert in (0, 4, -1):
            for user in (self.ligaleiter, self.staff):
                self.assertEqual(self._patch(v, {'phase': wert}, user).status_code, 422)
        self._assert_phase(v, P.GEPLANT)

    def test_fremder_user_403(self):
        v = self._v(P.GEPLANT)
        fremd = self.make_user('fremd')
        self.assertEqual(self._patch(v, {'phase': P.LAUFEND}, fremd).status_code, 403)
        self._assert_phase(v, P.GEPLANT)

    def test_ligaleiter_fremde_liga_403(self):
        andere_liga = self.make_liga(name='Andere Liga')
        v = self.make_veranstaltung(liga=andere_liga, phase=P.GEPLANT)
        self.assertEqual(self._patch(v, {'phase': P.LAUFEND}, self.ligaleiter).status_code, 403)

    def test_unauthentifiziert_401(self):
        v = self._v(P.GEPLANT)
        r = self.client.patch(f'{URL}/{v.id}', data='{"phase": 2}', content_type='application/json')
        self.assertEqual(r.status_code, 401)
