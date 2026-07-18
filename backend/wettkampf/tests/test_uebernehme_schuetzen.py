"""Tests für POST /mannschaften/{id}/uebernehme-schuetzen (Issue #117)."""

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Mannschaftsmitglied


class UebernehmeSchuetzenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein('Verein A', region=self.region, identifier='va')
        self.anderer_verein = self.make_verein('Verein B', region=self.region, identifier='vb')

        self.quelle = self.make_mannschaft(verein=self.verein, sportjahr=2025, nummer=1)
        self.ziel = self.make_mannschaft(verein=self.verein, sportjahr=2025, nummer=2)

        self.mitglied1 = self.make_mitglied(verein=self.verein, vorname='Erika', nachname='Schuetze')
        self.mitglied2 = self.make_mitglied(verein=self.verein, vorname='Max', nachname='Treffer')
        self.mitglied3 = self.make_mitglied(verein=self.verein, vorname='Otto', nachname='Bogen')
        Mannschaftsmitglied.objects.create(mannschaft=self.quelle, vereinsmitglied=self.mitglied1, rueckennummer=1)
        Mannschaftsmitglied.objects.create(mannschaft=self.quelle, vereinsmitglied=self.mitglied2, rueckennummer=2)
        Mannschaftsmitglied.objects.create(mannschaft=self.quelle, vereinsmitglied=self.mitglied3, rueckennummer=3)

    def _url(self, ziel_id):
        return f'/api/mannschaften/{ziel_id}/uebernehme-schuetzen'

    def test_happy_path_kopiert_mitglieder_und_rueckennummern_1_zu_1(self):
        resp = self.post_json(
            self._url(self.ziel.id), {'quelle_mannschaft_id': self.quelle.id}, user=self.staff
        )
        self.assertEqual(resp.status_code, 200)

        mitglieder = list(
            Mannschaftsmitglied.objects.filter(mannschaft=self.ziel)
            .values_list('vereinsmitglied_id', 'rueckennummer')
        )
        erwartet = {(self.mitglied1.id, 1), (self.mitglied2.id, 2), (self.mitglied3.id, 3)}
        self.assertEqual(set(mitglieder), erwartet)
        self.assertEqual(resp.json()['mitglieder_count'], 3)

    def test_ersetzt_bestehende_mitglieder_der_zielmannschaft(self):
        anderes_mitglied = self.make_mitglied(verein=self.verein, vorname='Alt', nachname='Bestand')
        Mannschaftsmitglied.objects.create(mannschaft=self.ziel, vereinsmitglied=anderes_mitglied, rueckennummer=9)

        resp = self.post_json(
            self._url(self.ziel.id), {'quelle_mannschaft_id': self.quelle.id}, user=self.staff
        )
        self.assertEqual(resp.status_code, 200)

        ziel_mitglieder = Mannschaftsmitglied.objects.filter(mannschaft=self.ziel)
        self.assertEqual(ziel_mitglieder.count(), 3)
        self.assertFalse(ziel_mitglieder.filter(vereinsmitglied=anderes_mitglied).exists())

    def test_verein_mismatch_wird_abgelehnt(self):
        fremde_mannschaft = self.make_mannschaft(verein=self.anderer_verein, sportjahr=2025, nummer=1)
        resp = self.post_json(
            self._url(self.ziel.id), {'quelle_mannschaft_id': fremde_mannschaft.id}, user=self.staff
        )
        self.assertEqual(resp.status_code, 400)

    def test_quelle_gleich_ziel_wird_abgelehnt(self):
        resp = self.post_json(
            self._url(self.quelle.id), {'quelle_mannschaft_id': self.quelle.id}, user=self.staff
        )
        self.assertEqual(resp.status_code, 400)

    def test_ligaleiter_ausserhalb_region_verboten(self):
        andere_region = self.make_region('Andere Region')
        ligaleiter = self.make_user('ligaleiter1')
        ligaleiter = self.grant(ligaleiter, 'add_mannschaftsmitglied', 'change_liga')
        # Ligaleiter-Scoping basiert auf verwaltete_ligen → Region; ohne verwaltete Liga
        # in dieser Region ist ligaleiter_region_ids() für ihn leer.
        self.assertNotEqual(andere_region.id, self.region.id)

        resp = self.post_json(
            self._url(self.ziel.id), {'quelle_mannschaft_id': self.quelle.id}, user=ligaleiter
        )
        self.assertEqual(resp.status_code, 403)

    def test_sportleiter_anderer_verein_verboten(self):
        sportleiter = self.make_user('sportleiter1')
        sportleiter = self.grant(sportleiter, 'add_mannschaftsmitglied', 'manage_own_verein')
        sportleiter.zugeordnete_vereine.add(self.anderer_verein)

        resp = self.post_json(
            self._url(self.ziel.id), {'quelle_mannschaft_id': self.quelle.id}, user=sportleiter
        )
        self.assertEqual(resp.status_code, 403)

    def test_sportleiter_eigener_verein_erlaubt(self):
        sportleiter = self.make_user('sportleiter2')
        sportleiter = self.grant(sportleiter, 'add_mannschaftsmitglied', 'manage_own_verein')
        sportleiter.zugeordnete_vereine.add(self.verein)

        resp = self.post_json(
            self._url(self.ziel.id), {'quelle_mannschaft_id': self.quelle.id}, user=sportleiter
        )
        self.assertEqual(resp.status_code, 200)

    def test_unauthenticated_wird_abgelehnt(self):
        resp = self.post_json(self._url(self.ziel.id), {'quelle_mannschaft_id': self.quelle.id})
        self.assertEqual(resp.status_code, 401)
