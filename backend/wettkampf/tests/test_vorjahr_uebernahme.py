"""Tests für GET /veranstaltungen/{id}/vorjahres-mannschaften (Issue #22, #64)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Mannschaft, Veranstaltung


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
        self.assertIn('liga_darueber', data)
        self.assertIn('eigene_liga', data)
        self.assertIn('ligen_darunter', data)
        self.assertTrue(data['eigene_liga']['veranstaltung_exists'])
        self.assertEqual(len(data['eigene_liga']['mannschaften']), 1)
        self.assertEqual(data['eigene_liga']['mannschaften'][0]['verein_name'], 'Verein A')
        self.assertTrue(data['liga_darueber']['veranstaltung_exists'])
        self.assertEqual(len(data['liga_darueber']['mannschaften']), 1)
        self.assertEqual(len(data['ligen_darunter']), 1)
        self.assertTrue(data['ligen_darunter'][0]['veranstaltung_exists'])
        self.assertEqual(len(data['ligen_darunter'][0]['mannschaften']), 1)

    def test_kein_vorjahr(self):
        """Wenn keine Vorjahres-Veranstaltung vorhanden, veranstaltung_exists=False."""
        # Vorjahres-Veranstaltungen löschen
        self.va_gauliga_2025.delete()
        resp = self.get(self._url(self.va_2026.id), user=self.staff)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data['eigene_liga']['veranstaltung_exists'])
        self.assertEqual(data['eigene_liga']['mannschaften'], [])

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
        self.assertIsNone(data['liga_darueber']['liga_id'])
        self.assertFalse(data['liga_darueber']['veranstaltung_exists'])
        self.assertEqual(data['ligen_darunter'], [])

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
        self.assertEqual(len(data['ligen_darunter']), 2)
        namen = {s['liga_name'] for s in data['ligen_darunter']}
        self.assertIn('Kreisliga', namen)
        self.assertIn('Kreisliga B', namen)
        # Alphabetisch sortiert: Kreisliga vor Kreisliga B
        self.assertEqual(data['ligen_darunter'][0]['liga_name'], 'Kreisliga')
        self.assertEqual(data['ligen_darunter'][1]['liga_name'], 'Kreisliga B')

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
        from django.contrib.auth.models import Group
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
        namen = [m['verein_name'] for m in data['eigene_liga']['mannschaften']]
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

        resp = self.get(self._url(self.va_2026.id), user=self.staff, gleiches_jahr='true')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertFalse(data['liga_darueber']['veranstaltung_exists'])
        self.assertEqual(data['liga_darueber']['mannschaften'], [])
        self.assertIsNone(data['liga_darueber']['liga_id'])

        self.assertFalse(data['eigene_liga']['veranstaltung_exists'])
        self.assertEqual(data['eigene_liga']['mannschaften'], [])
        self.assertIsNone(data['eigene_liga']['liga_id'])

        self.assertEqual(len(data['ligen_darunter']), 1)
        self.assertTrue(data['ligen_darunter'][0]['veranstaltung_exists'])
        self.assertEqual(len(data['ligen_darunter'][0]['mannschaften']), 1)
        self.assertEqual(data['ligen_darunter'][0]['mannschaften'][0]['verein_name'], 'Verein C')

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
        resp_explicit_false = self.get(self._url(self.va_2026.id), user=self.staff, gleiches_jahr='false')

        self.assertEqual(resp_default.status_code, 200)
        self.assertEqual(resp_explicit_false.status_code, 200)
        self.assertEqual(resp_default.json(), resp_explicit_false.json())

        data = resp_default.json()
        self.assertTrue(data['liga_darueber']['veranstaltung_exists'])
        self.assertEqual(len(data['liga_darueber']['mannschaften']), 1)
        self.assertTrue(data['eigene_liga']['veranstaltung_exists'])
        self.assertEqual(len(data['eigene_liga']['mannschaften']), 1)
        self.assertEqual(len(data['ligen_darunter']), 1)
        self.assertTrue(data['ligen_darunter'][0]['veranstaltung_exists'])
        self.assertEqual(len(data['ligen_darunter'][0]['mannschaften']), 1)
