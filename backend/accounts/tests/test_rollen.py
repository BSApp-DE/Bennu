"""Issue #110 — Rollenermittlung, AktiveRolle und die Endpoints /auth/rollen, /auth/aktive-rolle."""
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command

from accounts.models import AktiveRolle
from accounts.rollen import (
    ADMIN, AUSRICHTER, LIGALEITER, SPORTLEITER,
    ermittle_letzte_rolle, permissions_fuer_rolle, verfuegbare_rollen,
)
from tests_base import BaseAPITestCase

User = get_user_model()


class RollenTestBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        call_command('seed_roles')

    def user_mit(self, username, *gruppen):
        user = self.make_user(username=username)
        for g in gruppen:
            user.groups.add(Group.objects.get(name=g))
        return User.objects.get(pk=user.pk)

    def put_rolle(self, rolle, user=None):
        headers = self.auth(user) if user else {}
        return self.client.put(
            '/api/auth/aktive-rolle', data=json.dumps({'rolle': rolle}),
            content_type='application/json', **headers,
        )


class RollenErmittlungTests(RollenTestBase):
    def test_einzelrolle(self):
        self.assertEqual(verfuegbare_rollen(self.user_mit('s', 'Sportleiter')), [SPORTLEITER])
        self.assertEqual(verfuegbare_rollen(self.user_mit('l', 'Ligaleiter')), [LIGALEITER])
        self.assertEqual(verfuegbare_rollen(self.user_mit('a', 'Ausrichter')), [AUSRICHTER])

    def test_mehrfachrolle_in_fester_reihenfolge(self):
        user = self.user_mit('m', 'Ausrichter', 'Sportleiter')
        self.assertEqual(verfuegbare_rollen(user), [SPORTLEITER, AUSRICHTER])

    def test_staff_hat_alle_vier_rollen(self):
        self.assertEqual(
            verfuegbare_rollen(self.make_staff()), [ADMIN, LIGALEITER, SPORTLEITER, AUSRICHTER],
        )

    def test_ohne_rolle(self):
        user = self.make_user(username='nix')
        self.assertEqual(verfuegbare_rollen(user), [])
        self.assertIsNone(ermittle_letzte_rolle(user))
        self.assertFalse(AktiveRolle.objects.filter(user=user).exists())

    def test_rolle_ueber_direkte_user_permission(self):
        user = self.make_user(username='direkt')
        user = self.grant(user, 'run_wettkampftag') or User.objects.get(pk=user.pk)
        self.assertEqual(verfuegbare_rollen(user), [AUSRICHTER])


class PermissionsFuerRolleTests(RollenTestBase):
    def test_gruppenrechte_aus_seed_roles(self):
        user = self.user_mit('s', 'Sportleiter')
        perms = permissions_fuer_rolle(user, SPORTLEITER)
        self.assertIn('vereinsverwaltung.manage_own_verein', perms)
        self.assertNotIn('wettkampf.run_wettkampftag', perms)

    def test_direkte_user_permissions_kommen_hinzu(self):
        user = self.user_mit('s', 'Sportleiter')
        user = self.grant(user, 'run_wettkampftag') or User.objects.get(pk=user.pk)
        self.assertIn('wettkampf.run_wettkampftag', permissions_fuer_rolle(user, SPORTLEITER))

    def test_admin_hat_alle_permissions(self):
        perms = permissions_fuer_rolle(self.make_staff(), ADMIN)
        self.assertIn('wettkampf.run_wettkampftag', perms)
        self.assertIn('auth.add_group', perms)

    def test_staff_in_nicht_admin_rolle_nur_rollenrechte(self):
        perms = permissions_fuer_rolle(self.make_staff(), AUSRICHTER)
        self.assertIn('wettkampf.run_wettkampftag', perms)
        self.assertNotIn('vereinsverwaltung.manage_own_verein', perms)

    def test_rolle_erweitert_nie_ueber_gehaltene_rechte_hinaus(self):
        """Security-Review #110: Nur Diskriminator-Recht direkt vergeben → kein Rechte-Gewinn."""
        user = self.make_user(username='nur_diskriminator')
        user = self.grant(user, 'run_wettkampftag') or User.objects.get(pk=user.pk)
        perms = permissions_fuer_rolle(user, AUSRICHTER)
        self.assertEqual(perms, {'wettkampf.run_wettkampftag'})
        self.assertNotIn('wettkampf.change_match', perms)

    def test_entzogenes_gruppenrecht_kommt_nicht_ueber_rolle_zurueck(self):
        user = self.user_mit('a', 'Ausrichter')
        gruppe = Group.objects.get(name='Ausrichter')
        gruppe.permissions.remove(Permission.objects.get(codename='change_match'))
        user = User.objects.get(pk=user.pk)
        self.assertNotIn('wettkampf.change_match', permissions_fuer_rolle(user, AUSRICHTER))

    def test_nicht_gehaltene_rolle_liefert_leere_menge(self):
        user = self.make_user(username='nix')
        for rolle in (ADMIN, LIGALEITER, SPORTLEITER, AUSRICHTER):
            self.assertEqual(permissions_fuer_rolle(user, rolle), set())

    def test_unbekannte_rolle_leer(self):
        self.assertEqual(permissions_fuer_rolle(self.make_staff(), 'XYZ'), set())


class LetzteRolleTests(RollenTestBase):
    def test_einzelrolle_wird_beim_ersten_zugriff_persistiert(self):
        user = self.user_mit('s', 'Sportleiter')
        self.assertEqual(ermittle_letzte_rolle(user), SPORTLEITER)
        self.assertEqual(AktiveRolle.objects.get(user=user).rolle, SPORTLEITER)

    def test_bisherige_rolle_ueberlebt_spaeter_hinzukommende_rolle(self):
        user = self.user_mit('s', 'Sportleiter')
        ermittle_letzte_rolle(user)
        user.groups.add(Group.objects.get(name='Ausrichter'))
        user = User.objects.get(pk=user.pk)
        self.assertEqual(verfuegbare_rollen(user), [SPORTLEITER, AUSRICHTER])
        self.assertEqual(ermittle_letzte_rolle(user), SPORTLEITER)

    def test_nicht_mehr_verfuegbare_rolle_faellt_auf_erste_verfuegbare_zurueck(self):
        user = self.user_mit('m', 'Sportleiter', 'Ausrichter')
        AktiveRolle.objects.create(user=user, rolle=LIGALEITER)
        self.assertEqual(ermittle_letzte_rolle(user), SPORTLEITER)
        self.assertEqual(AktiveRolle.objects.get(user=user).rolle, SPORTLEITER)

    def test_gespeicherte_verfuegbare_rolle_bleibt(self):
        user = self.user_mit('m', 'Sportleiter', 'Ausrichter')
        AktiveRolle.objects.create(user=user, rolle=AUSRICHTER)
        self.assertEqual(ermittle_letzte_rolle(user), AUSRICHTER)


class RollenEndpointTests(RollenTestBase):
    def test_get_rollen_unauthenticated_401(self):
        self.assertEqual(self.get('/api/auth/rollen').status_code, 401)

    def test_get_rollen(self):
        user = self.user_mit('m', 'Ausrichter', 'Sportleiter')
        resp = self.get('/api/auth/rollen', user=user)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {
            'rollen': [
                {'key': 'SPORTLEITER', 'label': 'Sportleiter'},
                {'key': 'AUSRICHTER', 'label': 'Ausrichter'},
            ],
            'letzte_rolle': 'SPORTLEITER',
        })

    def test_get_rollen_ohne_rolle(self):
        resp = self.get('/api/auth/rollen', user=self.make_user(username='nix'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {'rollen': [], 'letzte_rolle': None})

    def test_put_unauthenticated_401(self):
        self.assertEqual(self.put_rolle('SPORTLEITER').status_code, 401)

    def test_put_setzt_und_persistiert(self):
        user = self.user_mit('m', 'Sportleiter', 'Ausrichter')
        resp = self.put_rolle('AUSRICHTER', user)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['letzte_rolle'], 'AUSRICHTER')
        self.assertEqual(AktiveRolle.objects.get(user=user).rolle, AUSRICHTER)
        self.assertEqual(self.get('/api/auth/rollen', user=user).json()['letzte_rolle'], 'AUSRICHTER')

    def test_put_nicht_gehaltene_rolle_403(self):
        user = self.user_mit('s', 'Sportleiter')
        resp = self.put_rolle('LIGALEITER', user)
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(AktiveRolle.objects.filter(user=user, rolle=LIGALEITER).exists())

    def test_put_admin_rolle_ohne_staff_403(self):
        self.assertEqual(self.put_rolle('ADMIN', self.user_mit('s', 'Sportleiter')).status_code, 403)

    def test_put_unbekannter_key_422(self):
        self.assertEqual(self.put_rolle('GOTT', self.make_staff()).status_code, 422)

    def test_staff_kann_auf_jede_rolle_schalten(self):
        staff = self.make_staff()
        for rolle in (LIGALEITER, SPORTLEITER, AUSRICHTER, ADMIN):
            self.assertEqual(self.put_rolle(rolle, staff).status_code, 200)

    def test_put_wirkt_nur_auf_eigenen_user(self):
        a = self.user_mit('a', 'Sportleiter', 'Ausrichter')
        b = self.user_mit('b', 'Sportleiter', 'Ausrichter')
        self.put_rolle('AUSRICHTER', a)
        self.assertFalse(AktiveRolle.objects.filter(user=b).exists())

    def test_me_enthaelt_rollen_und_letzte_rolle(self):
        user = self.user_mit('m', 'Sportleiter', 'Ausrichter')
        data = self.get('/api/auth/me', user=user).json()
        self.assertEqual(data['rollen'], ['SPORTLEITER', 'AUSRICHTER'])
        self.assertEqual(data['letzte_rolle'], 'SPORTLEITER')

    def test_me_ohne_rolle(self):
        data = self.get('/api/auth/me', user=self.make_user(username='nix')).json()
        self.assertEqual(data['rollen'], [])
        self.assertIsNone(data['letzte_rolle'])
