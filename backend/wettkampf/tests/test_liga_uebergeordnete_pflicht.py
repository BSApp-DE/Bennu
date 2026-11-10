"""Bug #133: Ligaleiter müssen eine übergeordnete Liga angeben (nur eigene Ligen wählbar)."""

from tests_base import BaseAPITestCase
from wettkampf.models import Liga

LIGEN_URL = '/api/ligen'


class UebergeordnetePflichtTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()
        self.ligaleiter = self.grant(self.make_user('ll'), 'change_liga', 'add_liga')
        self.eigene = Liga.objects.create(
            name='Eigene', region=self.region, disziplin=self.disziplin, verantwortlicher=self.ligaleiter,
        )
        self.fremde = Liga.objects.create(name='Fremde', region=self.region, disziplin=self.disziplin)
        self.staff = self.make_staff()

    def _payload(self, **extra):
        return {
            'name': 'Neu', 'region_id': self.region.id, 'disziplin_id': self.disziplin.id,
            'verantwortlicher_id': self.ligaleiter.id, **extra,
        }

    def test_ligaleiter_ohne_uebergeordnete_400(self):
        r = self.post_json(LIGEN_URL, self._payload(), user=self.ligaleiter)
        self.assertEqual(r.status_code, 400)

    def test_ligaleiter_mit_eigener_uebergeordneter_ok(self):
        r = self.post_json(LIGEN_URL, self._payload(uebergeordnete_liga_id=self.eigene.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['uebergeordnete_liga_id'], self.eigene.id)

    def test_ligaleiter_mit_fremder_uebergeordneter_403(self):
        r = self.post_json(LIGEN_URL, self._payload(uebergeordnete_liga_id=self.fremde.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_staff_darf_wurzel_liga_anlegen(self):
        r = self.post_json(LIGEN_URL, {
            'name': 'Wurzel', 'region_id': self.region.id, 'disziplin_id': self.disziplin.id,
        }, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_patch_ligaleiter_entfernt_uebergeordnete_400(self):
        kind = Liga.objects.create(
            name='Kind', region=self.region, disziplin=self.disziplin,
            verantwortlicher=self.ligaleiter, uebergeordnete_liga=self.eigene,
        )
        r = self.patch_json(f'{LIGEN_URL}/{kind.id}', {'uebergeordnete_liga_id': None}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 400)

    def test_patch_bestehende_liga_ohne_elternliga_bleibt_speicherbar(self):
        r = self.patch_json(f'{LIGEN_URL}/{self.eigene.id}', {'name': 'Umbenannt'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_patch_unveraenderte_fremde_elternliga_ok(self):
        kind = Liga.objects.create(
            name='Kind', region=self.region, disziplin=self.disziplin,
            verantwortlicher=self.ligaleiter, uebergeordnete_liga=self.fremde,
        )
        r = self.patch_json(f'{LIGEN_URL}/{kind.id}', {'name': 'Umbenannt'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_patch_auf_fremde_elternliga_403(self):
        kind = Liga.objects.create(
            name='Kind', region=self.region, disziplin=self.disziplin,
            verantwortlicher=self.ligaleiter, uebergeordnete_liga=self.eigene,
        )
        r = self.patch_json(f'{LIGEN_URL}/{kind.id}', {'uebergeordnete_liga_id': self.fremde.id}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_patch_selbst_als_elternliga_400(self):
        kind = Liga.objects.create(
            name='Kind', region=self.region, disziplin=self.disziplin,
            verantwortlicher=self.ligaleiter, uebergeordnete_liga=self.eigene,
        )
        r = self.patch_json(f'{LIGEN_URL}/{kind.id}', {'uebergeordnete_liga_id': kind.id}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 400)
