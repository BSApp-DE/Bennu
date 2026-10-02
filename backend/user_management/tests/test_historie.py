"""Issue #77 — Benutzer-Änderungshistorie: Protokollierung + GET /api/users/historie."""
from django.contrib.auth.models import Group
from django.core import mail
from django.test import override_settings

from accounts.models import UserTOTP
from tests_base import BaseAPITestCase
from user_management.models import BenutzerAenderung
from vereinsverwaltung.models import VereinsEinladung

HISTORIE_URL = '/api/users/historie'
A = BenutzerAenderung.Aktion


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HistorieBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.verein = self.make_verein()
        self.g_sport, _ = Group.objects.get_or_create(name='Sportleiter')
        self.g_aus, _ = Group.objects.get_or_create(name='Ausrichter')
        self.ziel = self.make_user('ziel')

    def eintraege(self, aktion=None):
        qs = BenutzerAenderung.objects.all()
        return qs.filter(aktion=aktion) if aktion else qs


class VereinZuordnungHistorieTests(HistorieBase):
    def test_add_schreibt_eintrag_mit_rollen_schnappschuss(self):
        self.ziel.groups.add(self.g_sport)
        r = self.post_json(f'/api/vereine/{self.verein.id}/benutzer/{self.ziel.id}', {}, self.staff)
        self.assertEqual(r.status_code, 204)
        e = self.eintraege(A.VEREIN_ZUGEORDNET).get()
        self.assertEqual(e.benutzer, self.ziel)
        self.assertEqual(e.akteur, self.staff)
        self.assertEqual(e.verein, self.verein)
        self.assertEqual(e.verein_name, 'TV Test')
        self.assertEqual(e.rolle, 'Sportleiter')

    def test_erneutes_add_ist_idempotent(self):
        url = f'/api/vereine/{self.verein.id}/benutzer/{self.ziel.id}'
        self.post_json(url, {}, self.staff)
        self.post_json(url, {}, self.staff)
        self.assertEqual(self.eintraege(A.VEREIN_ZUGEORDNET).count(), 1)

    def test_remove_schreibt_eintrag(self):
        self.verein.mitarbeiter.add(self.ziel)
        self.ziel.groups.add(self.g_aus)
        r = self.delete(f'/api/vereine/{self.verein.id}/benutzer/{self.ziel.id}', self.staff)
        self.assertEqual(r.status_code, 204)
        e = self.eintraege(A.VEREIN_ENTFERNT).get()
        self.assertEqual(e.rolle, 'Ausrichter')
        self.assertEqual(e.akteur_name, 'staff')

    def test_remove_ohne_zuordnung_schreibt_nichts(self):
        self.delete(f'/api/vereine/{self.verein.id}/benutzer/{self.ziel.id}', self.staff)
        self.assertEqual(self.eintraege().count(), 0)

    def test_einladen_bestehender_user(self):
        r = self.post_json(
            f'/api/vereine/{self.verein.id}/einladen',
            {'email': self.ziel.email, 'rolle': 'Sportleiter'}, self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.eintraege(A.ROLLE_HINZUGEFUEGT).get().rolle, 'Sportleiter')
        self.assertEqual(self.eintraege(A.VEREIN_ZUGEORDNET).get().rolle, 'Sportleiter')
        # zweiter Aufruf: keine Änderung -> kein neuer Eintrag
        self.post_json(
            f'/api/vereine/{self.verein.id}/einladen',
            {'email': self.ziel.email, 'rolle': 'Sportleiter'}, self.staff,
        )
        self.assertEqual(self.eintraege().count(), 2)

    def test_registrierung_via_einladung(self):
        einladung = VereinsEinladung.objects.create(
            verein=self.verein, email='neu@example.de', rolle='Ausrichter',
            eingeladen_von=self.staff,
        )
        r = self.post_json(
            f'/api/auth/einladung/{einladung.token}/registrieren',
            {'username': 'neuling', 'password': 'Sup3rGeheim!Pass',
             'password_confirm': 'Sup3rGeheim!Pass'},
        )
        self.assertEqual(r.status_code, 200, r.content)
        aktionen = set(self.eintraege().values_list('aktion', flat=True))
        self.assertEqual(
            aktionen, {A.BENUTZER_ANGELEGT, A.ROLLE_HINZUGEFUEGT, A.VEREIN_ZUGEORDNET},
        )
        for e in self.eintraege():
            self.assertEqual(e.akteur, self.staff)
            self.assertEqual(e.benutzer_name, 'neuling')
        self.assertEqual(self.eintraege(A.VEREIN_ZUGEORDNET).get().rolle, 'Ausrichter')


class UserManagementHistorieTests(HistorieBase):
    def test_create_user_schreibt_angelegt_und_rollen(self):
        r = self.post_json(
            '/api/users',
            {'username': 'frisch', 'password': 'Sup3rGeheim!Pass', 'groups': [self.g_sport.id]},
            self.staff,
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.eintraege(A.BENUTZER_ANGELEGT).get().benutzer_name, 'frisch')
        self.assertEqual(self.eintraege(A.ROLLE_HINZUGEFUEGT).get().rolle, 'Sportleiter')

    def test_update_user_gruppen_diff(self):
        self.ziel.groups.add(self.g_sport)
        r = self.patch_json(f'/api/users/{self.ziel.id}', {'groups': [self.g_aus.id]}, self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.eintraege(A.ROLLE_HINZUGEFUEGT).get().rolle, 'Ausrichter')
        self.assertEqual(self.eintraege(A.ROLLE_ENTFERNT).get().rolle, 'Sportleiter')

    def test_update_user_gleiche_gruppen_kein_eintrag(self):
        self.ziel.groups.add(self.g_sport)
        self.patch_json(f'/api/users/{self.ziel.id}', {'groups': [self.g_sport.id]}, self.staff)
        self.assertEqual(self.eintraege().count(), 0)

    def test_update_user_flags(self):
        r = self.patch_json(
            f'/api/users/{self.ziel.id}', {'is_staff': True, 'is_active': False}, self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            self.eintraege(A.STAFF_GEAENDERT).get().details, {'alt': False, 'neu': True},
        )
        self.assertEqual(
            self.eintraege(A.AKTIV_GEAENDERT).get().details, {'alt': True, 'neu': False},
        )

    def test_update_user_unveraenderte_flags_kein_eintrag(self):
        self.patch_json(
            f'/api/users/{self.ziel.id}', {'is_staff': False, 'is_active': True}, self.staff,
        )
        self.assertEqual(self.eintraege().count(), 0)

    def test_delete_user_behaelt_eintraege_lesbar(self):
        self.verein.mitarbeiter.add(self.ziel)
        self.post_json(f'/api/vereine/{self.verein.id}/benutzer/{self.ziel.id}', {}, self.staff)
        ziel_id = self.ziel.id
        r = self.delete(f'/api/users/{ziel_id}', self.staff)
        self.assertEqual(r.status_code, 204)
        e = self.eintraege(A.BENUTZER_GELOESCHT).get()
        self.assertIsNone(e.benutzer)
        self.assertEqual(e.benutzer_name, 'ziel')
        data = self.get(HISTORIE_URL, self.staff, suche='ziel').json()
        self.assertTrue(all(i['benutzer_geloescht'] for i in data['items']))
        self.assertEqual(data['total'], 1)

    def test_verein_geloescht_behaelt_namen(self):
        self.post_json(f'/api/vereine/{self.verein.id}/benutzer/{self.ziel.id}', {}, self.staff)
        self.verein.delete()
        e = self.eintraege(A.VEREIN_ZUGEORDNET).get()
        self.assertIsNone(e.verein)
        self.assertEqual(e.verein_name, 'TV Test')

    def test_totp_reset_nur_bei_vorhandenem_totp(self):
        self.delete(f'/api/users/{self.ziel.id}/totp', self.staff)
        self.assertEqual(self.eintraege(A.TOTP_ZURUECKGESETZT).count(), 0)
        UserTOTP.objects.create(user=self.ziel, secret='JBSWY3DPEHPK3PXP', is_active=True)
        r = self.delete(f'/api/users/{self.ziel.id}/totp', self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(self.eintraege(A.TOTP_ZURUECKGESETZT).count(), 1)


class HistorieEndpointTests(HistorieBase):
    def setUp(self):
        super().setUp()
        self.andere = self.make_user('andere')
        v2 = self.make_verein(name='SV Zwei', region=self.verein.region, identifier='svzwei')
        self.v2 = v2
        for u, v in ((self.ziel, self.verein), (self.andere, v2)):
            self.post_json(f'/api/vereine/{v.id}/benutzer/{u.id}', {}, self.staff)
        self.patch_json(f'/api/users/{self.ziel.id}', {'is_active': False}, self.staff)

    def test_401_unauthentifiziert(self):
        self.assertEqual(self.client.get(HISTORIE_URL).status_code, 401)

    def test_403_nicht_staff(self):
        for name, grp in (('lig', 'Ligaleiter'), ('spo', 'Sportleiter')):
            g, _ = Group.objects.get_or_create(name=grp)
            u = self.make_user(name)
            u.groups.add(g)
            self.assertEqual(self.get(HISTORIE_URL, u).status_code, 403)

    def test_staff_sieht_alles_mit_schema(self):
        r = self.get(HISTORIE_URL, self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['total'], 3)
        item = data['items'][0]
        for key in ('id', 'zeitpunkt', 'benutzer_id', 'benutzer_name', 'benutzer_geloescht',
                    'akteur_name', 'aktion', 'verein_id', 'verein_name', 'rolle', 'details'):
            self.assertIn(key, item)
        # neueste zuerst
        self.assertEqual(item['aktion'], A.AKTIV_GEAENDERT)

    def test_filter_benutzer_id(self):
        data = self.get(HISTORIE_URL, self.staff, benutzer_id=self.andere.id).json()
        self.assertEqual(data['total'], 1)

    def test_filter_suche(self):
        data = self.get(HISTORIE_URL, self.staff, suche='AND').json()
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['items'][0]['benutzer_name'], 'andere')

    def test_filter_aktion(self):
        data = self.get(HISTORIE_URL, self.staff, aktion=A.VEREIN_ZUGEORDNET).json()
        self.assertEqual(data['total'], 2)

    def test_filter_verein_id(self):
        data = self.get(HISTORIE_URL, self.staff, verein_id=self.v2.id).json()
        self.assertEqual(data['total'], 1)

    def test_pagination(self):
        seite1 = self.get(HISTORIE_URL, self.staff, limit=2, offset=0).json()
        seite2 = self.get(HISTORIE_URL, self.staff, limit=2, offset=2).json()
        self.assertEqual(seite1['total'], 3)
        self.assertEqual(len(seite1['items']), 2)
        self.assertEqual(len(seite2['items']), 1)
        ids = [i['id'] for i in seite1['items'] + seite2['items']]
        self.assertEqual(len(set(ids)), 3)

    def test_limit_wird_auf_200_gekappt(self):
        r = self.get(HISTORIE_URL, self.staff, limit=100000)
        self.assertEqual(r.status_code, 200)

    def test_kollidiert_nicht_mit_user_id_routen(self):
        self.assertEqual(self.get(HISTORIE_URL, self.staff).status_code, 200)
