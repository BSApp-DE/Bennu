"""Tests für TICKET-873 (Region-Hierarchie-Kürzel), TICKET-283 (Region-Filter Sportleiter),
TICKET-576 (Verein-Identifier Kaskadierung)."""

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied

REGIONEN_URL = '/api/regionen'
VEREINE_URL = '/api/vereine'


# ── TICKET-873: Region.get_volles_kuerzel() ────────────────────────────────────

class RegionVollesKuerzelTests(BaseAPITestCase):

    def test_standalone_region(self):
        region = Region.objects.create(region_name='DSB', region_kuerzel='D', region_typ='Bundesverband')
        self.assertEqual(region.get_volles_kuerzel(), 'D')

    def test_two_level_hierarchy(self):
        parent = Region.objects.create(region_name='DSB', region_kuerzel='D', region_typ='Bundesverband')
        child = Region.objects.create(
            region_name='Württemberg', region_kuerzel='WT', region_typ='Landesverband',
            region_uebergeordnet=parent
        )
        self.assertEqual(child.get_volles_kuerzel(), 'DWT')

    def test_three_level_hierarchy(self):
        dsb = Region.objects.create(region_name='DSB', region_kuerzel='D', region_typ='Bundesverband')
        wt = Region.objects.create(
            region_name='Württemberg', region_kuerzel='WT', region_typ='Landesverband',
            region_uebergeordnet=dsb
        )
        st = Region.objects.create(
            region_name='Stuttgart', region_kuerzel='ST', region_typ='Bezirk',
            region_uebergeordnet=wt
        )
        self.assertEqual(st.get_volles_kuerzel(), 'DWTST')

    def test_api_response_contains_region_kuerzel_volles(self):
        staff = self.make_staff()
        dsb = Region.objects.create(region_name='DSB', region_kuerzel='D', region_typ='Bundesverband')
        Region.objects.create(
            region_name='Württemberg', region_kuerzel='WT', region_typ='Landesverband',
            region_uebergeordnet=dsb
        )
        r = self.get(REGIONEN_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        data = {item['region_name']: item for item in r.json()}
        self.assertEqual(data['DSB']['region_kuerzel_volles'], 'D')
        self.assertEqual(data['Württemberg']['region_kuerzel_volles'], 'DWT')

    def test_verein_api_response_contains_region_kuerzel_volles(self):
        staff = self.make_staff()
        dsb = Region.objects.create(region_name='DSB', region_kuerzel='D', region_typ='Bundesverband')
        wt = Region.objects.create(
            region_name='Württemberg', region_kuerzel='WT', region_typ='Landesverband',
            region_uebergeordnet=dsb
        )
        verein = self.make_verein(region=wt, identifier='DWTTEST1')
        r = self.get(f'{VEREINE_URL}/{verein.id}', user=staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['region_kuerzel_volles'], 'DWT')


# ── TICKET-283: Sportleiter sieht nur eigene Region ───────────────────────────

class SportleiterRegionFilterTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.eigene_region = self.make_region('Eigene Region')
        self.fremde_region = self.make_region('Fremde Region')
        self.sportleiter = self.make_user('sportleiter')
        self.grant(self.sportleiter, 'manage_own_verein')
        self.verein = self.make_verein(region=self.eigene_region, name='TV Eigen', identifier='eigen1')
        self.verein.mitarbeiter.add(self.sportleiter)

    def test_sportleiter_sieht_nur_eigene_region(self):
        r = self.get(REGIONEN_URL, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        names = [x['region_name'] for x in r.json()]
        self.assertIn('Eigene Region', names)
        self.assertNotIn('Fremde Region', names)

    def test_staff_sieht_alle_regionen(self):
        r = self.get(REGIONEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        names = [x['region_name'] for x in r.json()]
        self.assertIn('Eigene Region', names)
        self.assertIn('Fremde Region', names)

    def test_sportleiter_mehrere_vereine_verschiedene_regionen(self):
        """Sportleiter mit Vereinen in 2 Regionen sieht beide."""
        zweite_region = self.make_region('Zweite Region')
        v2 = self.make_verein(region=zweite_region, name='TV Zwei', identifier='zwei1')
        v2.mitarbeiter.add(self.sportleiter)
        r = self.get(REGIONEN_URL, user=self.sportleiter)
        names = [x['region_name'] for x in r.json()]
        self.assertIn('Eigene Region', names)
        self.assertIn('Zweite Region', names)
        self.assertNotIn('Fremde Region', names)


# ── TICKET-576: Identifier-Änderung kaskadiert Mitgliedsnummern ───────────────

class VereinIdentifierKaskadierungTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Test', identifier='ALTID')

    def test_identifier_aenderung_kaskadiert_mitgliedsnummern(self):
        m1 = self.make_mitglied(verein=self.verein, nr='ALTID001')
        m2 = self.make_mitglied(verein=self.verein, nr='ALTID002')
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'identifier': 'NEUID'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m1.refresh_from_db()
        m2.refresh_from_db()
        self.assertEqual(m1.mitgliedsnummer, 'NEUID001')
        self.assertEqual(m2.mitgliedsnummer, 'NEUID002')

    def test_identifier_aenderung_ohne_passendes_prefix_bleibt_unveraendert(self):
        """Mitgliedsnummer ohne alten Identifier-Prefix wird nicht angefasst."""
        m = self.make_mitglied(verein=self.verein, nr='ANDERESPFX999')
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'identifier': 'NEUID'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual(m.mitgliedsnummer, 'ANDERESPFX999')

    def test_identifier_unveraendert_keine_kaskadierung(self):
        """Kein Update wenn Identifier gleich bleibt."""
        m = self.make_mitglied(verein=self.verein, nr='ALTID001')
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'name': 'Neuer Name'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual(m.mitgliedsnummer, 'ALTID001')

    def test_identifier_aenderung_gemischte_mitglieder(self):
        """Nur Mitglieder mit altem Prefix werden aktualisiert; andere bleiben unverändert."""
        m_mit_prefix = self.make_mitglied(verein=self.verein, nr='ALTID010')
        m_ohne_prefix = self.make_mitglied(verein=self.verein, nr='EXTERN99')
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'identifier': 'NEUID'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m_mit_prefix.refresh_from_db()
        m_ohne_prefix.refresh_from_db()
        self.assertEqual(m_mit_prefix.mitgliedsnummer, 'NEUID010')
        self.assertEqual(m_ohne_prefix.mitgliedsnummer, 'EXTERN99')
