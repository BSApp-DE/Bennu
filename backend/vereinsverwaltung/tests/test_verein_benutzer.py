"""Tests für Verein-Benutzer-Zuordnung und Ligaleiter-Scope bei create_verein."""
from django.contrib.auth.models import Group

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Verein

VEREINE_URL = '/api/vereine'


class VereinBenutzerBase(BaseAPITestCase):
    """Basisklasse: legt Region, Verein und einen Ligaleiter in dieser Region an."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('Testregion')
        self.verein = self.make_verein(region=self.region, name='TV Test', identifier='tvtest1')
        self.ligaleiter = self._make_ligaleiter('ligaleiter1', self.region)
        self.other_user = self.make_user('nobody')

    def _make_ligaleiter(self, username, region):
        """Erstellt einen Ligaleiter-User mit eigener Liga in der angegebenen Region.

        Erteilt alle Kernrechte, die ein Ligaleiter für Vereins-Operationen braucht
        (change_liga identifiziert ihn als Ligaleiter, add/change_verein für Verein-CRUD).
        """
        user = self.make_user(username)
        user = self.grant(user, 'change_liga', 'add_verein', 'change_verein')
        disziplin = self.make_disziplin()
        from wettkampf.models import Liga
        Liga.objects.create(
            name=f'Liga_{username}',
            region=region,
            disziplin=disziplin,
            verantwortlicher=user,
        )
        return user

    def benutzer_url(self, verein_id=None):
        vid = verein_id or self.verein.id
        return f'{VEREINE_URL}/{vid}/benutzer'

    def benutzer_user_url(self, user_id, verein_id=None):
        return f'{self.benutzer_url(verein_id)}/{user_id}'


class VereinBenutzerListTests(VereinBenutzerBase):

    def test_list_unauthenticated(self):
        r = self.get(self.benutzer_url())
        self.assertEqual(r.status_code, 401)

    def test_list_regular_user_forbidden(self):
        r = self.get(self.benutzer_url(), user=self.other_user)
        self.assertEqual(r.status_code, 403)

    def test_list_staff_ok_empty(self):
        r = self.get(self.benutzer_url(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_list_ligaleiter_in_region_ok(self):
        r = self.get(self.benutzer_url(), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_list_ligaleiter_outside_region_forbidden(self):
        other_region = self.make_region('Andere Region')
        other_verein = self.make_verein(region=other_region, name='TV Fremd', identifier='tvfremd')
        r = self.get(self.benutzer_url(other_verein.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_list_shows_assigned_user(self):
        self.verein.mitarbeiter.add(self.other_user)
        r = self.get(self.benutzer_url(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        ids = [u['id'] for u in r.json()]
        self.assertIn(self.other_user.id, ids)

    def test_list_verein_not_found(self):
        r = self.get(f'{VEREINE_URL}/999999/benutzer', user=self.staff)
        self.assertEqual(r.status_code, 404)


class VereinBenutzerAddTests(VereinBenutzerBase):

    def test_add_unauthenticated(self):
        r = self.client.post(self.benutzer_user_url(self.other_user.id))
        self.assertEqual(r.status_code, 401)

    def test_add_regular_user_forbidden(self):
        r = self.post_json(self.benutzer_user_url(self.other_user.id), {}, user=self.other_user)
        self.assertEqual(r.status_code, 403)

    def test_add_staff_ok(self):
        r = self.post_json(self.benutzer_user_url(self.other_user.id), {}, user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertIn(self.other_user, self.verein.mitarbeiter.all())

    def test_add_ligaleiter_in_region_ok(self):
        target = self.make_user('target1')
        r = self.post_json(self.benutzer_user_url(target.id), {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 204)
        self.assertIn(target, self.verein.mitarbeiter.all())

    def test_add_ligaleiter_outside_region_forbidden(self):
        other_region = self.make_region('Weit weg')
        other_verein = self.make_verein(region=other_region, name='TV Fremd2', identifier='tvfremd2')
        target = self.make_user('target2')
        r = self.post_json(self.benutzer_user_url(target.id, other_verein.id), {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_add_user_not_found(self):
        r = self.post_json(f'{VEREINE_URL}/{self.verein.id}/benutzer/999999', {}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_add_verein_not_found(self):
        r = self.post_json(f'{VEREINE_URL}/999999/benutzer/{self.other_user.id}', {}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_add_idempotent(self):
        """Doppeltes Hinzufügen wirft keinen Fehler."""
        self.verein.mitarbeiter.add(self.other_user)
        r = self.post_json(self.benutzer_user_url(self.other_user.id), {}, user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(self.verein.mitarbeiter.filter(pk=self.other_user.pk).count(), 1)


class VereinBenutzerRemoveTests(VereinBenutzerBase):

    def setUp(self):
        super().setUp()
        self.verein.mitarbeiter.add(self.other_user)

    def test_remove_unauthenticated(self):
        r = self.client.delete(self.benutzer_user_url(self.other_user.id))
        self.assertEqual(r.status_code, 401)

    def test_remove_regular_user_forbidden(self):
        r = self.delete(self.benutzer_user_url(self.other_user.id), user=self.other_user)
        self.assertEqual(r.status_code, 403)

    def test_remove_staff_ok(self):
        r = self.delete(self.benutzer_user_url(self.other_user.id), user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertNotIn(self.other_user, self.verein.mitarbeiter.all())

    def test_remove_ligaleiter_in_region_ok(self):
        r = self.delete(self.benutzer_user_url(self.other_user.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 204)
        self.assertNotIn(self.other_user, self.verein.mitarbeiter.all())

    def test_remove_ligaleiter_outside_region_forbidden(self):
        other_region = self.make_region('Fern')
        other_verein = self.make_verein(region=other_region, name='TV Fern', identifier='tvfern')
        other_verein.mitarbeiter.add(self.other_user)
        r = self.delete(self.benutzer_user_url(self.other_user.id, other_verein.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_remove_verein_not_found(self):
        r = self.delete(f'{VEREINE_URL}/999999/benutzer/{self.other_user.id}', user=self.staff)
        self.assertEqual(r.status_code, 404)


class LigaleiterCreateVereinTests(VereinBenutzerBase):
    """Ligaleiter darf Vereine nur in seiner Region anlegen."""

    def _verein_data(self, region_id, identifier='tvnew1'):
        return {
            'name': 'TV Neu',
            'identifier': identifier,
            'region_id': region_id,
            'website': '',
            'description': '',
        }

    def test_create_verein_ligaleiter_in_region(self):
        r = self.post_json(VEREINE_URL, self._verein_data(self.region.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Verein.objects.filter(identifier='tvnew1').exists())

    def test_create_verein_ligaleiter_outside_region(self):
        other_region = self.make_region('Fremde Region')
        r = self.post_json(VEREINE_URL, self._verein_data(other_region.id, 'tvnew2'), user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Verein.objects.filter(identifier='tvnew2').exists())

    def test_create_verein_regular_user_forbidden(self):
        r = self.post_json(VEREINE_URL, self._verein_data(self.region.id, 'tvnew3'), user=self.other_user)
        self.assertEqual(r.status_code, 403)
