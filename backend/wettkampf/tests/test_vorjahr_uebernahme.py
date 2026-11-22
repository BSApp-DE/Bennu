"""Tests für GET /veranstaltungen/{id}/vorjahres-mannschaften (Issue #22, #64)."""

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Mannschaft


class VorjahresMannschaftenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()

        # Liga-Hierarchie: Oberliga → Gauliga → Kreisliga
        self.oberliga = Liga.objects.create(
            name='Oberliga', region=self.region, disziplin=self.disziplin
        )
        self.gauliga = Liga.objects.create(
            name='Gauliga', region=self.region, disziplin=self.disziplin,
            uebergeordnete_liga=self.oberliga,
        )
        self.kreisliga = Liga.objects.create(
            name='Kreisliga', region=self.region, disziplin=self.disziplin,
            uebergeordnete_liga=self.gauliga,
        )

        # Aktuelle Veranstaltung (2026, Gauliga)
        self.va_2026 = self.make_veranstaltung(
            name='Gauliga 2026', liga=self.gauliga, ligaleiter=self.staff, sportjahr=2026
        )

        # Vorjahres-Veranstaltungen (2025)
        self.va_oberliga_2025 = self.make_veranstaltung(
            name='Oberliga 2025', liga=self.oberliga, ligaleiter=self.staff, sportjahr=2025
        )
        self.va_gauliga_2025 = self.make_veranstaltung(
            name='Gauliga 2025', liga=self.gauliga, ligaleiter=self.staff, sportjahr=2025
        )
        self.va_kreisliga_2025 = self.make_veranstaltung(
            name='Kreisliga 2025', liga=self.kreisliga, ligaleiter=self.staff, sportjahr=2025
        )

        # Vereine
        self.verein_a = self.make_verein('Verein A', region=self.region, identifier='va')
        self.verein_b = self.make_verein('Verein B', region=self.region, identifier='vb')
        self.verein_c = self.make_verein('Verein C', region=self.region, identifier='vc')

    def _url(self, va_id):
        return f'/api/veranstaltungen/{va_id}/vorjahres-mannschaften'

    def test_happy_path(self):
        """Gibt drei Sektionen mit Vorjahres-Mannschaften zurück."""
        Mannschaft.objects.create(verein=self.verein_a, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_gauliga_2025)
        Mannschaft.objects.create(verein=self.verein_b, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_oberliga_2025)
        Mannschaft.objects.create(verein=self.verein_c, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_kreisliga_2025)

        resp = self.get(self._url(self.va_2026.id), user=self.staff)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('league_above', data)
        self.assertIn('own_league', data)
        self.assertIn('leagues_below', data)
        self.assertTrue(data['own_league']['event_exists'])
        self.assertEqual(len(data['own_league']['teams']), 1)
        self.assertEqual(data['own_league']['teams'][0]['club_name'], 'Verein A')
        self.assertTrue(data['league_above']['event_exists'])
        self.assertEqual(len(data['league_above']['teams']), 1)
        self.assertEqual(len(data['leagues_below']), 1)
        self.assertTrue(data['leagues_below'][0]['event_exists'])
        self.assertEqual(len(data['leagues_below'][0]['teams']), 1)

    def test_kein_vorjahr(self):
        """Wenn keine Vorjahres-Veranstaltung vorhanden, veranstaltung_exists=False."""
        # Vorjahres-Veranstaltungen löschen
        self.va_gauliga_2025.delete()
        resp = self.get(self._url(self.va_2026.id), user=self.staff)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data['own_league']['event_exists'])
        self.assertEqual(data['own_league']['teams'], [])

    def test_keine_nachbarliga(self):
        """Liga ohne Ober-/Unterliga gibt leere Sektionen zurück."""
        standalone_liga = Liga.objects.create(
            name='Standalone', region=self.region, disziplin=self.disziplin
        )
        va = self.make_veranstaltung(
            name='Standalone 2026', liga=standalone_liga, ligaleiter=self.staff, sportjahr=2026
        )
        resp = self.get(self._url(va.id), user=self.staff)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsNone(data['league_above']['league_id'])
        self.assertFalse(data['league_above']['event_exists'])
        self.assertEqual(data['leagues_below'], [])

    def test_mehrere_unterligen(self):
        """Liga mit mehreren Unterligen liefert alle in ligen_darunter."""
        kreisliga2 = Liga.objects.create(
            name='Kreisliga B', region=self.region, disziplin=self.disziplin,
            uebergeordnete_liga=self.gauliga,
        )
        va_kreisliga2_2025 = self.make_veranstaltung(
            name='Kreisliga B 2025', liga=kreisliga2, ligaleiter=self.staff, sportjahr=2025
        )
        verein_d = self.make_verein('Verein D', region=self.region, identifier='vd')
        Mannschaft.objects.create(verein=self.verein_c, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_kreisliga_2025)
        Mannschaft.objects.create(verein=verein_d, sportjahr=2025, nummer=1,
                                  veranstaltung=va_kreisliga2_2025)

        resp = self.get(self._url(self.va_2026.id), user=self.staff)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data['leagues_below']), 2)
        namen = {s['league_name'] for s in data['leagues_below']}
        self.assertIn('Kreisliga', namen)
        self.assertIn('Kreisliga B', namen)
        # Alphabetisch sortiert: Kreisliga vor Kreisliga B
        self.assertEqual(data['leagues_below'][0]['league_name'], 'Kreisliga')
        self.assertEqual(data['leagues_below'][1]['league_name'], 'Kreisliga B')

    def test_unauthenticated(self):
        resp = self.get(self._url(self.va_2026.id))
        self.assertEqual(resp.status_code, 401)

    def test_forbidden(self):
        """Normaler User ohne Rechte bekommt 403."""
        user = self.make_user('nobody')
        resp = self.get(self._url(self.va_2026.id), user=user)
        self.assertEqual(resp.status_code, 403)

    def test_not_found(self):
        resp = self.get(self._url(99999), user=self.staff)
        self.assertEqual(resp.status_code, 404)

    def test_ligaleiter_sieht_nur_eigene_region(self):
        """Ligaleiter bekommt nur Mannschaften aus seiner Region."""
        ligaleiter = self.make_user('ll')
        self.grant(ligaleiter, 'change_veranstaltung', 'view_veranstaltung', 'change_liga')
        # Ligaleiter verwaltet die Gauliga
        self.gauliga.verantwortlicher = ligaleiter
        self.gauliga.save()
        ligaleiter.verwaltete_ligen.add(self.gauliga)

        region2 = self.make_region('Andere Region')
        verein_fremd = self.make_verein('Fremder Verein', region=region2, identifier='fremد')
        # Mannschaft in eigener Region und in fremder Region
        Mannschaft.objects.create(verein=self.verein_a, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_gauliga_2025)
        Mannschaft.objects.create(verein=verein_fremd, sportjahr=2025, nummer=2,
                                  veranstaltung=self.va_gauliga_2025)

        resp = self.get(self._url(self.va_2026.id), user=ligaleiter)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        # Nur Verein A (eigene Region) soll angezeigt werden
        namen = [m['club_name'] for m in data['own_league']['teams']]
        self.assertIn('Verein A', namen)
        self.assertNotIn('Fremder Verein', namen)

    def test_gleiches_jahr_liefert_nur_ligen_darunter(self):
        """Bei gleiches_jahr=true werden liga_darueber/eigene_liga als leere Stubs
        zurückgegeben, nur ligen_darunter wird mit Mannschaften aus dem gleichen
        Sportjahr (statt dem Vorjahr) befüllt."""
        va_kreisliga_2026 = self.make_veranstaltung(
            name='Kreisliga 2026', liga=self.kreisliga, ligaleiter=self.staff, sportjahr=2026
        )
        Mannschaft.objects.create(verein=self.verein_c, sportjahr=2026, nummer=1,
                                  veranstaltung=va_kreisliga_2026)

        resp = self.get(self._url(self.va_2026.id), user=self.staff, same_year='true')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertFalse(data['league_above']['event_exists'])
        self.assertEqual(data['league_above']['teams'], [])
        self.assertIsNone(data['league_above']['league_id'])

        self.assertFalse(data['own_league']['event_exists'])
        self.assertEqual(data['own_league']['teams'], [])
        self.assertIsNone(data['own_league']['league_id'])

        self.assertEqual(len(data['leagues_below']), 1)
        self.assertTrue(data['leagues_below'][0]['event_exists'])
        self.assertEqual(len(data['leagues_below'][0]['teams']), 1)
        self.assertEqual(data['leagues_below'][0]['teams'][0]['club_name'], 'Verein C')

    def test_gleiches_jahr_false_ist_unveraendertes_verhalten(self):
        """gleiches_jahr=false (bzw. weggelassen) verhält sich exakt wie bisher —
        Regressionsschutz für das Default-Verhalten."""
        Mannschaft.objects.create(verein=self.verein_a, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_gauliga_2025)
        Mannschaft.objects.create(verein=self.verein_b, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_oberliga_2025)
        Mannschaft.objects.create(verein=self.verein_c, sportjahr=2025, nummer=1,
                                  veranstaltung=self.va_kreisliga_2025)

        resp_default = self.get(self._url(self.va_2026.id), user=self.staff)
        resp_explicit_false = self.get(self._url(self.va_2026.id), user=self.staff, same_year='false')

        self.assertEqual(resp_default.status_code, 200)
        self.assertEqual(resp_explicit_false.status_code, 200)
        self.assertEqual(resp_default.json(), resp_explicit_false.json())

        data = resp_default.json()
        self.assertTrue(data['league_above']['event_exists'])
        self.assertEqual(len(data['league_above']['teams']), 1)
        self.assertTrue(data['own_league']['event_exists'])
        self.assertEqual(len(data['own_league']['teams']), 1)
        self.assertEqual(len(data['leagues_below']), 1)
        self.assertTrue(data['leagues_below'][0]['event_exists'])
        self.assertEqual(len(data['leagues_below'][0]['teams']), 1)
