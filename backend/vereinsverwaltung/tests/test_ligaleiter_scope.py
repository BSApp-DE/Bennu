"""Tests für Ligaleiter-Scope-Checks und DSGVO-Anonymisierung."""
import datetime

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import Liga, Mannschaft, Mannschaftsmitglied

VEREINE_URL = '/api/vereine'
MITGLIEDER_URL = '/api/mitglieder'


class LigaleiterScopeBase(BaseAPITestCase):
    """Basisklasse: Ligaleiter mit Liga in eigener Region."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('Eigene Region')
        self.other_region = self.make_region('Fremde Region')
        self.ligaleiter = self._make_ligaleiter('ll1', self.region)
        self.verein = self.make_verein(region=self.region, name='TV Eigen', identifier='tvein1')
        self.fremder_verein = self.make_verein(region=self.other_region, name='TV Fremd', identifier='tvfrmd1')

    def _make_ligaleiter(self, username, region):
        user = self.make_user(username)
        user = self.grant(
            user,
            'change_liga', 'add_verein', 'change_verein',
            'add_vereinsmitglied', 'change_vereinsmitglied', 'delete_vereinsmitglied',
            'add_mannschaft', 'change_mannschaft', 'delete_mannschaft',
        )
        Liga.objects.create(
            name=f'Liga_{username}', region=region,
            disziplin=self.make_disziplin(), verantwortlicher=user,
        )
        return user


class LigaleiterUpdateVereinTests(LigaleiterScopeBase):

    def test_update_verein_in_region_ok(self):
        r = self.patch_json(f'{VEREINE_URL}/{self.verein.id}', {'name': 'TV Neu'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        self.assertEqual(self.verein.name, 'TV Neu')

    def test_update_verein_outside_region_forbidden(self):
        r = self.patch_json(f'{VEREINE_URL}/{self.fremder_verein.id}', {'name': 'X'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_update_verein_staff_always_ok(self):
        r = self.patch_json(f'{VEREINE_URL}/{self.fremder_verein.id}', {'name': 'Y'}, user=self.staff)
        self.assertEqual(r.status_code, 200)


class LigaleiterCreateMitgliedTests(LigaleiterScopeBase):

    def _mitglied_data(self, verein_id, nr='LLTEST01'):
        return {
            'vorname': 'Test', 'nachname': 'Schütze',
            'geburtsdatum': '1995-01-01', 'nationalitaet': 'DE',
            'mitgliedsnummer': nr, 'verein_id': verein_id,
            'beitrittsdatum': '2020-01-01',
        }

    def test_create_mitglied_in_region_ok(self):
        r = self.post_json(MITGLIEDER_URL, self._mitglied_data(self.verein.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_create_mitglied_outside_region_forbidden(self):
        r = self.post_json(MITGLIEDER_URL, self._mitglied_data(self.fremder_verein.id, 'LLTEST02'),
                           user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)


class DeleteMitgliedDsgvoTests(LigaleiterScopeBase):
    """DSGVO-Anonymisierung wenn Mitglied in Mannschaft (FK PROTECT)."""

    def setUp(self):
        super().setUp()
        self.mitglied = self.make_mitglied(verein=self.verein, vorname='Hans', nachname='Muster', nr='DSGVO001')

    def test_delete_mitglied_ok(self):
        r = self.delete(f'{MITGLIEDER_URL}/{self.mitglied.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Vereinsmitglied.objects.filter(pk=self.mitglied.pk).exists())

    def test_delete_mitglied_in_mannschaft_anonymisiert(self):
        """Mitglied in Mannschaft → DSGVO-Anonymisierung statt 500."""
        veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)
        mannschaft = self.make_mannschaft(verein=self.verein, veranstaltung=veranstaltung)
        Mannschaftsmitglied.objects.create(
            mannschaft=mannschaft, vereinsmitglied=self.mitglied, rueckennummer=1
        )
        r = self.delete(f'{MITGLIEDER_URL}/{self.mitglied.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['status'], 'anonymisiert')
        self.mitglied.refresh_from_db()
        # Name bleibt für Ergebnislisten erhalten (siehe Issue #68)
        self.assertEqual(self.mitglied.vorname, 'Hans')
        self.assertEqual(self.mitglied.nachname, 'Muster')
        self.assertIsNone(self.mitglied.user)
        self.assertEqual(self.mitglied.geburtsdatum, datetime.date(1900, 1, 1))
        self.assertEqual(self.mitglied.nationalitaet, 'XX')
        self.assertEqual(self.mitglied.mitgliedsnummer, f'DSGVO-{self.mitglied.pk}')

    def test_delete_mitglied_not_found(self):
        r = self.delete(f'{MITGLIEDER_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_delete_mitglied_forbidden(self):
        other = self.make_user('noright')
        r = self.delete(f'{MITGLIEDER_URL}/{self.mitglied.id}', user=other)
        self.assertEqual(r.status_code, 403)


class LigaleiterMannschaftScopeTests(LigaleiterScopeBase):

    def test_create_mannschaft_in_region_ok(self):
        r = self.post_json('/api/mannschaften', {
            'verein_id': self.verein.id, 'sportjahr': 2025, 'disziplin_id': self.make_disziplin().id
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Mannschaft.objects.filter(verein=self.verein, sportjahr=2025).exists())

    def test_create_mannschaft_outside_region_forbidden(self):
        r = self.post_json('/api/mannschaften', {
            'verein_id': self.fremder_verein.id, 'sportjahr': 2025, 'disziplin_id': self.make_disziplin().id
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_delete_mannschaft_in_region_ok(self):
        m = self.make_mannschaft(verein=self.verein, sportjahr=2025)
        r = self.delete(f'/api/mannschaften/{m.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 204)

    def test_delete_mannschaft_outside_region_forbidden(self):
        m = self.make_mannschaft(verein=self.fremder_verein, sportjahr=2025)
        r = self.delete(f'/api/mannschaften/{m.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)
