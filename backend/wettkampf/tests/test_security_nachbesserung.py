"""Security-Review-Nachbesserungen: #117 (Quell-Veranstaltung beim Zuordnen) und
Hauptverantwortlicher einer Liga (nur Staff oder er selbst darf ihn ändern)."""
from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung

LIGA_PERMS = ('change_liga', 'view_liga', 'view_veranstaltung', 'change_veranstaltung', 'change_mannschaft',
              'view_mannschaft')


class AssignQuelleFremdTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, identifier='q1')
        self.liga_a = self.make_liga('Liga A', region=self.region)
        self.liga_b = self.make_liga('Liga B', region=self.region)
        self.leiter_a = self.grant(self.make_user('lla'), *LIGA_PERMS)
        self.leiter_b = self.grant(self.make_user('llb'), *LIGA_PERMS)
        self.liga_a.verantwortlicher = self.leiter_a
        self.liga_a.save()
        self.liga_b.verantwortlicher = self.leiter_b
        self.liga_b.save()
        self.v_a = self.make_veranstaltung('VA', liga=self.liga_a, phase=Veranstaltung.Phase.GEPLANT)
        self.v_b = self.make_veranstaltung('VB', liga=self.liga_b, phase=Veranstaltung.Phase.GEPLANT)
        self.m = self.make_mannschaft(verein=self.verein, sportjahr=self.v_b.sportjahr)
        self.m.veranstaltung = self.v_b
        self.m.save()

    def test_ligaleiter_zieht_mannschaft_nicht_aus_fremder_veranstaltung(self):
        r = self.post_json(f'/api/mannschaften/{self.m.id}/assign', {'veranstaltung_id': self.v_a.id},
                           user=self.leiter_a)
        self.assertEqual(r.status_code, 403)
        self.m.refresh_from_db()
        self.assertEqual(self.m.veranstaltung_id, self.v_b.id)

    def test_staff_darf_verschieben(self):
        r = self.post_json(f'/api/mannschaften/{self.m.id}/assign', {'veranstaltung_id': self.v_a.id},
                           user=self.make_staff())
        self.assertEqual(r.status_code, 200)

    def test_ligaleiter_meldet_pool_mannschaft_in_eigene_veranstaltung(self):
        self.m.veranstaltung = None
        self.m.save()
        r = self.post_json(f'/api/mannschaften/{self.m.id}/assign', {'veranstaltung_id': self.v_a.id},
                           user=self.leiter_a)
        self.assertEqual(r.status_code, 200)


class HauptverantwortlicherTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.liga = self.make_liga(region=self.make_region())
        # Bug #133: Ligaleiter-Ligen brauchen eine übergeordnete Liga.
        self.liga.uebergeordnete_liga = self.make_liga('Wurzel', region=self.liga.region)
        self.liga.save()
        self.primaer = self.grant(self.make_user('primaer'), 'change_liga', 'view_liga')
        self.co = self.grant(self.make_user('co'), 'change_liga', 'view_liga')
        self.liga.verantwortlicher = self.primaer
        self.liga.save()
        self.liga.co_verantwortliche.add(self.co)
        self.url = f'/api/ligen/{self.liga.id}'

    def test_co_kann_hauptverantwortlichen_nicht_verdraengen_oder_entfernen(self):
        for wert in (self.co.id, None):
            r = self.patch_json(self.url, {'verantwortlicher_id': wert}, user=self.co)
            self.assertEqual(r.status_code, 403)
        self.liga.refresh_from_db()
        self.assertEqual(self.liga.verantwortlicher_id, self.primaer.id)

    def test_co_kann_andere_felder_weiter_aendern(self):
        r = self.patch_json(self.url, {'name': 'Neu', 'verantwortlicher_id': self.primaer.id}, user=self.co)
        self.assertEqual(r.status_code, 200)

    def test_hauptverantwortlicher_und_staff_duerfen(self):
        self.assertEqual(
            self.patch_json(self.url, {'verantwortlicher_id': self.primaer.id}, user=self.primaer).status_code, 200)
        self.assertEqual(
            self.patch_json(self.url, {'verantwortlicher_id': self.co.id}, user=self.make_staff()).status_code, 200)
