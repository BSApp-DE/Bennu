"""Tests für Issue #7: Liga Co-Ligaleiter-Datenmodell + Scoping."""

from tests_base import BaseAPITestCase
from vereinsverwaltung.utils import ligaleiter_region_ids, verwaltete_liga_ids
from wettkampf.models import Liga

LIGEN_URL = '/api/ligen'
VERANSTALTUNGEN_URL = '/api/veranstaltungen'


class VerwalteteLigaIdsTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()
        self.primaer = self.make_user('primaer')
        self.co = self.make_user('co')
        self.fremd = self.make_user('fremd')
        self.liga = self.make_liga(region=self.region, disziplin=self.disziplin)
        self.liga.verantwortlicher = self.primaer
        self.liga.save()
        self.liga.co_verantwortliche.add(self.co)

    def test_primaerer_ligaleiter_in_ids(self):
        self.assertEqual(verwaltete_liga_ids(self.primaer), {self.liga.id})

    def test_co_ligaleiter_in_ids(self):
        self.assertEqual(verwaltete_liga_ids(self.co), {self.liga.id})

    def test_fremder_user_nicht_in_ids(self):
        self.assertEqual(verwaltete_liga_ids(self.fremd), set())

    def test_ligaleiter_region_ids_beruecksichtigt_co_ligaleiter(self):
        self.assertIn(self.region.id, ligaleiter_region_ids(self.co))
        self.assertEqual(ligaleiter_region_ids(self.fremd), set())


class UpdateLigaCoVerantwortlicheTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.disziplin = self.make_disziplin()
        self.primaer = self.make_user('primaer2')
        self.primaer = self.grant(self.primaer, 'change_liga', 'view_liga')
        self.co = self.make_user('co2')
        self.co = self.grant(self.co, 'change_liga')
        self.kandidat = self.make_user('kandidat')
        self.kandidat = self.grant(self.kandidat, 'change_liga')
        self.nicht_ligaleiter = self.make_user('normalo')
        self.fremder_ligaleiter = self.make_user('fremdligaleiter')
        self.fremder_ligaleiter = self.grant(self.fremder_ligaleiter, 'change_liga')
        self.liga = Liga.objects.create(
            name='Testliga', region=self.region, disziplin=self.disziplin, verantwortlicher=self.primaer,
            # Bug #133: Ligaleiter-Ligen brauchen eine übergeordnete Liga.
            uebergeordnete_liga=Liga.objects.create(
                name='Wurzel', region=self.region, disziplin=self.disziplin,
            ),
        )
        self.liga.co_verantwortliche.add(self.co)

    def test_primaerer_ligaleiter_darf_co_verantwortliche_setzen(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.liga.id}',
            {'co_verantwortliche_ids': [self.kandidat.id]},
            user=self.primaer,
        )
        self.assertEqual(r.status_code, 200)
        self.liga.refresh_from_db()
        self.assertEqual(set(self.liga.co_verantwortliche.values_list('id', flat=True)), {self.kandidat.id})
        body = r.json()
        self.assertEqual([c['id'] for c in body['co_verantwortliche']], [self.kandidat.id])

    def test_bestehender_co_ligaleiter_darf_co_verantwortliche_setzen(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.liga.id}',
            {'co_verantwortliche_ids': [self.co.id, self.kandidat.id]},
            user=self.co,
        )
        self.assertEqual(r.status_code, 200)
        self.liga.refresh_from_db()
        self.assertEqual(
            set(self.liga.co_verantwortliche.values_list('id', flat=True)), {self.co.id, self.kandidat.id},
        )

    def test_fremder_ligaleiter_ohne_zustaendigkeit_verboten(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.liga.id}',
            {'co_verantwortliche_ids': [self.kandidat.id]},
            user=self.fremder_ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_admin_uneingeschraenkt(self):
        staff = self.make_staff()
        r = self.patch_json(
            f'{LIGEN_URL}/{self.liga.id}',
            {'co_verantwortliche_ids': [self.kandidat.id]},
            user=staff,
        )
        self.assertEqual(r.status_code, 200)

    def test_ziel_ohne_change_liga_permission_abgelehnt(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.liga.id}',
            {'co_verantwortliche_ids': [self.nicht_ligaleiter.id]},
            user=self.primaer,
        )
        self.assertEqual(r.status_code, 400)

    def test_co_verantwortliche_entfernen_erlaubt(self):
        r = self.patch_json(
            f'{LIGEN_URL}/{self.liga.id}',
            {'co_verantwortliche_ids': []},
            user=self.primaer,
        )
        self.assertEqual(r.status_code, 200)
        self.liga.refresh_from_db()
        self.assertEqual(self.liga.co_verantwortliche.count(), 0)

    def test_get_liga_liefert_co_verantwortliche(self):
        r = self.get(f'{LIGEN_URL}/{self.liga.id}', user=self.primaer)
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual([c['id'] for c in body['co_verantwortliche']], [self.co.id])


class VeranstaltungScopingDurchCoLigaleiterTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.co = self.make_user('co_scoping')
        self.co = self.grant(self.co, 'change_liga', 'view_veranstaltung')
        self.staff_fuer_ligaleitung = self.make_staff('staff_fuer_ligaleitung')
        self.liga = self.make_liga()
        self.liga.co_verantwortliche.add(self.co)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff_fuer_ligaleitung)
        self.andere_liga = self.make_liga(name='Andere Liga')
        self.andere_veranstaltung = self.make_veranstaltung(
            liga=self.andere_liga, ligaleiter=self.staff_fuer_ligaleitung, name='Andere Veranstaltung',
        )

    def test_co_ligaleiter_sieht_nur_eigene_veranstaltung(self):
        r = self.get(VERANSTALTUNGEN_URL, user=self.co)
        self.assertEqual(r.status_code, 200)
        ids = [v['id'] for v in r.json()]
        self.assertIn(self.veranstaltung.id, ids)
        self.assertNotIn(self.andere_veranstaltung.id, ids)


class ListLigenCoLigaleiterScopingTests(BaseAPITestCase):
    """Regression: GET /api/ligen filterte bislang nur auf Liga.verantwortlicher — ein
    Co-Ligaleiter (nur in co_verantwortliche, nicht primärer verantwortlicher) sah dadurch
    weder die eigene Liga in der Übersicht noch im 'übergeordnete Liga'-Dropdown des
    Liga-Formulars."""

    def setUp(self):
        super().setUp()
        self.co = self.grant(self.make_user('co_list'), 'view_liga', 'change_liga')
        self.liga = self.make_liga(name='Eigene Liga')
        self.liga.co_verantwortliche.add(self.co)
        self.fremde_liga = self.make_liga(name='Fremde Liga')

    def test_co_ligaleiter_sieht_eigene_liga_in_liste(self):
        r = self.get(LIGEN_URL, user=self.co)
        self.assertEqual(r.status_code, 200)
        ids = [l['id'] for l in r.json()]
        self.assertIn(self.liga.id, ids)
        self.assertNotIn(self.fremde_liga.id, ids)
