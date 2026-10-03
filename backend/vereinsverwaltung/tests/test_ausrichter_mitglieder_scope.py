"""Issue #83 — Ausrichter sieht Vereinsmitglieder nur der Vereine seines Wettkampftags (±1 Tag).

Rollen-Scopes für GET /api/mitglieder und GET /api/mitglieder/{id} sind additiv (Vereinigung).
"""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Wettkampftag

URL = '/api/mitglieder'
HEUTE = datetime.date.today()


class AusrichterMitgliederScopeTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.heim = self.make_verein(region=self.region, name='Heim-Verein', identifier='heim1')
        self.gast = self.make_verein(region=self.region, name='Gast-Verein', identifier='gast1')
        self.fremd = self.make_verein(region=self.region, name='Fremd-Verein', identifier='fremd1')
        self.m_heim = self.make_mitglied(self.heim, 'Heinz', 'Heim')
        self.m_gast = self.make_mitglied(self.gast, 'Gerda', 'Gast')
        self.m_fremd = self.make_mitglied(self.fremd, 'Frieda', 'Fremd')

        self.ausrichter = self.grant(self.make_user('ausrichter'), 'run_wettkampftag', 'view_vereinsmitglied')
        self.ausrichter.zugeordnete_vereine.add(self.heim)

        self.liga = self.make_liga()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)
        for nummer, verein in enumerate((self.heim, self.gast), start=1):
            Mannschaft.objects.create(
                verein=verein, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=nummer,
            )
        self.tag = Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1, datum=HEUTE, ausrichter=self.heim,
        )

    def _ids(self, user, **params):
        r = self.get(URL, user=user, **params)
        self.assertEqual(r.status_code, 200)
        return {m['id'] for m in r.json()}

    def _setze_datum(self, tage):
        self.tag.datum = HEUTE + datetime.timedelta(days=tage)
        self.tag.save()

    # ── Liste ─────────────────────────────────────────────────────────────────

    def test_ausrichter_sieht_nur_teilnehmende_vereine(self):
        self.assertEqual(self._ids(self.ausrichter), {self.m_heim.id, self.m_gast.id})

    def test_fenster_gestern_und_morgen_sichtbar(self):
        for tage in (-1, 1):
            self._setze_datum(tage)
            self.assertEqual(self._ids(self.ausrichter), {self.m_heim.id, self.m_gast.id}, tage)

    def test_ausserhalb_des_fensters_leere_liste(self):
        for tage in (-2, 2, 30):
            self._setze_datum(tage)
            self.assertEqual(self._ids(self.ausrichter), set(), tage)

    def test_ausrichter_ohne_eigenen_wettkampftag_sieht_nichts(self):
        self.tag.ausrichter = self.gast
        self.tag.save()
        self.assertEqual(self._ids(self.ausrichter), set())

    def test_anderer_wettkampftag_der_veranstaltung_zaehlt_nicht(self):
        """Fenster gilt pro Wettkampftag des Ausrichters, nicht für fremde Tage derselben Veranstaltung."""
        self._setze_datum(10)
        Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=2, datum=HEUTE, ausrichter=self.fremd,
        )
        self.assertEqual(self._ids(self.ausrichter), set())

    def test_verein_filter_auf_fremden_verein_ergibt_leere_liste(self):
        self.assertEqual(self._ids(self.ausrichter, verein_id=self.fremd.id), set())

    def test_verein_filter_auf_teilnehmenden_verein(self):
        self.assertEqual(self._ids(self.ausrichter, verein_id=self.gast.id), {self.m_gast.id})

    # ── Einzelabruf ───────────────────────────────────────────────────────────

    def test_einzelabruf_teilnehmender_verein_200(self):
        r = self.get(f'{URL}/{self.m_gast.id}', user=self.ausrichter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['id'], self.m_gast.id)

    def test_einzelabruf_fremder_verein_403(self):
        self.assertEqual(self.get(f'{URL}/{self.m_fremd.id}', user=self.ausrichter).status_code, 403)

    def test_einzelabruf_ausserhalb_des_fensters_403(self):
        self._setze_datum(5)
        self.assertEqual(self.get(f'{URL}/{self.m_gast.id}', user=self.ausrichter).status_code, 403)

    # ── Schreibzugriff / Auth ─────────────────────────────────────────────────

    def test_ausrichter_darf_mitglied_nicht_aendern_oder_loeschen(self):
        self.assertEqual(
            self.patch_json(f'{URL}/{self.m_gast.id}', {'bio': 'x'}, user=self.ausrichter).status_code, 403,
        )
        self.assertEqual(self.delete(f'{URL}/{self.m_gast.id}', user=self.ausrichter).status_code, 403)

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.client.get(f'{URL}/{self.m_gast.id}').status_code, 401)

    # ── Mehrfachrollen / andere Rollen unverändert ────────────────────────────

    def test_doppelrolle_sportleiter_und_ausrichter_sieht_vereinigung(self):
        user = self.grant(self.make_user('doppel'), 'manage_own_verein', 'run_wettkampftag',
                          'view_vereinsmitglied')
        user.zugeordnete_vereine.add(self.fremd)  # eigener Verein (Sportleiter), nimmt nicht teil
        self.tag.ausrichter = self.heim
        self.tag.save()
        self.heim.mitarbeiter.add(user)  # zugleich Ausrichter des Heim-Vereins
        self.assertEqual(
            self._ids(user), {self.m_fremd.id, self.m_heim.id, self.m_gast.id},
        )
        self.assertEqual(self.get(f'{URL}/{self.m_gast.id}', user=user).status_code, 200)
        self.assertEqual(self.get(f'{URL}/{self.m_fremd.id}', user=user).status_code, 200)

    def test_reiner_sportleiter_sieht_nur_eigenen_verein(self):
        user = self.grant(self.make_user('sport'), 'manage_own_verein', 'view_vereinsmitglied')
        user.zugeordnete_vereine.add(self.gast)
        self.assertEqual(self._ids(user), {self.m_gast.id})
        self.assertEqual(self.get(f'{URL}/{self.m_heim.id}', user=user).status_code, 403)

    def test_ligaleiter_sieht_mitglieder_seiner_region(self):
        andere_region = self.make_region('Andere Region')
        fremde = self.make_verein(region=andere_region, name='Andere', identifier='andere1')
        m_andere = self.make_mitglied(fremde, 'Anna', 'Andere')
        user = self.grant(self.make_user('liga'), 'change_liga', 'view_vereinsmitglied')
        self.liga.region = self.region
        self.liga.verantwortlicher = user
        self.liga.save()
        ids = self._ids(user)
        self.assertIn(self.m_heim.id, ids)
        self.assertNotIn(m_andere.id, ids)
        self.assertEqual(self.get(f'{URL}/{m_andere.id}', user=user).status_code, 403)

    def test_staff_sieht_alle(self):
        staff = self.make_staff()
        self.assertEqual(
            self._ids(staff), {self.m_heim.id, self.m_gast.id, self.m_fremd.id},
        )
        self.assertEqual(self.get(f'{URL}/{self.m_fremd.id}', user=staff).status_code, 200)
