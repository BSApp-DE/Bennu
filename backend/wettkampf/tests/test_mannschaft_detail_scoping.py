"""Issue #124 — GET /api/mannschaften/{id}: Ligaleiter sieht Pool-Mannschaften (veranstaltung=NULL)
der Vereine seiner Region, zusätzlich Mannschaften in Veranstaltungen eigener Ligen."""
from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region

URL = '/api/mannschaften'


class MannschaftDetailScopingTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.fremde_region = Region.objects.create(
            region_name='Fremdregion', region_kuerzel='FR', region_typ='Landesverband',
        )
        self.verein = self.make_verein('Eigener Verein', region=self.region, identifier='ev')
        self.fremder_verein = self.make_verein('Fremder Verein', region=self.fremde_region, identifier='fv')

        self.liga = self.make_liga('Eigene Liga', region=self.region)
        self.fremde_liga = self.make_liga('Fremde Liga', region=self.fremde_region)
        self.ligaleiter = self.grant(self.make_user('ll'), 'change_liga', 'view_mannschaft')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.pool_eigen = self.make_mannschaft(verein=self.verein)
        self.pool_fremd = self.make_mannschaft(verein=self.fremder_verein)
        self.in_eigener_liga = self.make_mannschaft(
            verein=self.fremder_verein, nummer=2,
            veranstaltung=self.make_veranstaltung(liga=self.liga),
        )
        self.in_fremder_liga = self.make_mannschaft(
            verein=self.fremder_verein, nummer=3,
            veranstaltung=self.make_veranstaltung('Fremd', liga=self.fremde_liga),
        )

    def _get(self, mannschaft, user):
        return self.get(f'{URL}/{mannschaft.id}', user=user)

    def test_ligaleiter_pool_eigene_region(self):
        r = self._get(self.pool_eigen, self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()['veranstaltung_id'])

    def test_ligaleiter_pool_fremde_region(self):
        self.assertEqual(self._get(self.pool_fremd, self.ligaleiter).status_code, 404)

    def test_ligaleiter_veranstaltung_eigene_liga(self):
        self.assertEqual(self._get(self.in_eigener_liga, self.ligaleiter).status_code, 200)

    def test_ligaleiter_veranstaltung_fremde_liga_und_region(self):
        self.assertEqual(self._get(self.in_fremder_liga, self.ligaleiter).status_code, 404)

    def test_sportleiter_eigener_und_fremder_verein(self):
        sl = self.grant(self.make_user('sl'), 'manage_own_verein', 'view_mannschaft')
        sl.zugeordnete_vereine.add(self.verein)
        self.assertEqual(self._get(self.pool_eigen, sl).status_code, 200)
        self.assertEqual(self._get(self.pool_fremd, sl).status_code, 404)

    def test_admin_sieht_alles(self):
        staff = self.make_staff()
        self.assertEqual(self._get(self.pool_fremd, staff).status_code, 200)
        self.assertEqual(self._get(self.pool_eigen, staff).status_code, 200)

    def test_ohne_token_401(self):
        self.assertEqual(self.client.get(f'{URL}/{self.pool_eigen.id}').status_code, 401)
