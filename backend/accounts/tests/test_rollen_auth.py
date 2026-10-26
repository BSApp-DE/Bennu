"""Issue #111 — RollenJWTAuth erzwingt die aktive Rolle (Header `X-Active-Role`)."""
import datetime
import json
import re
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import SimpleTestCase

from accounts.auth import effektiver_user
from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Wettkampftag

User = get_user_model()
MITGLIEDER_URL = '/api/mitglieder'
HEADER = 'HTTP_X_ACTIVE_ROLE'


class RollenAuthBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        call_command('seed_roles')  # Rechte kommen wie im Betrieb über die Standardgruppen

    def user_mit(self, username, *gruppen):
        user = self.make_user(username)
        for g in gruppen:
            user.groups.add(Group.objects.get(name=g))
        return User.objects.get(pk=user.pk)

    def req(self, method, url, user=None, rolle=None, data=None):
        extra = dict(self.auth(user)) if user else {}
        if rolle is not None:
            extra[HEADER] = rolle
        kwargs = {'content_type': 'application/json'} if data is not None else {}
        body = json.dumps(data) if data is not None else None
        fn = getattr(self.client, method)
        return fn(url, data=body, **kwargs, **extra) if body is not None else fn(url, **extra)


class DoppelrolleTests(RollenAuthBase):
    """Sportleiter+Ausrichter (Heim-Verein hostet, Gast-Verein nimmt teil)."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.heim = self.make_verein(region=self.region, name='Heim-Verein', identifier='heim1')
        self.gast = self.make_verein(region=self.region, name='Gast-Verein', identifier='gast1')
        self.m_heim = self.make_mitglied(self.heim, 'Heinz', 'Heim')
        self.m_gast = self.make_mitglied(self.gast, 'Gerda', 'Gast')

        self.user = self.user_mit('doppel', 'Sportleiter', 'Ausrichter')
        self.user.zugeordnete_vereine.add(self.heim)

        self.veranstaltung = self.make_veranstaltung(liga=self.make_liga())
        for nr, verein in enumerate((self.heim, self.gast), start=1):
            Mannschaft.objects.create(
                verein=verein, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=nr,
            )
        Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1, datum=datetime.date.today(), ausrichter=self.heim,
        )

    def _mitglied(self, verein, nr):
        return {
            'vorname': 'Neu', 'nachname': 'Schütze', 'geburtsjahr': 1999, 'nationalitaet': 'DE',
            'mitgliedsnummer': nr, 'verein_id': verein.id, 'beitrittsdatum': '2020-01-01',
        }

    def _ids(self, rolle):
        r = self.req('get', MITGLIEDER_URL, self.user, rolle)
        self.assertEqual(r.status_code, 200)
        return {m['id'] for m in r.json()}

    def test_ohne_header_unveraendert_vereinigung(self):
        r = self.req('post', MITGLIEDER_URL, self.user, None, self._mitglied(self.gast, 'N1'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._ids(None), {self.m_heim.id, self.m_gast.id, r.json()['id']})

    def test_leerer_header_wie_ohne_header(self):
        r = self.req('post', MITGLIEDER_URL, self.user, '', self._mitglied(self.gast, 'N2'))
        self.assertEqual(r.status_code, 200)

    def test_als_sportleiter_keine_nachmeldung_fuer_fremdes_team(self):
        r = self.req('post', MITGLIEDER_URL, self.user, 'SPORTLEITER', self._mitglied(self.gast, 'N3'))
        self.assertEqual(r.status_code, 403)

    def test_als_sportleiter_eigener_verein_ok(self):
        r = self.req('post', MITGLIEDER_URL, self.user, 'SPORTLEITER', self._mitglied(self.heim, 'N4'))
        self.assertEqual(r.status_code, 200)

    def test_als_ausrichter_nachmeldung_fuer_fremdes_team_ok(self):
        r = self.req('post', MITGLIEDER_URL, self.user, 'AUSRICHTER', self._mitglied(self.gast, 'N5'))
        self.assertEqual(r.status_code, 200)

    def test_scope_der_mitgliederliste_je_rolle(self):
        self.assertEqual(self._ids('SPORTLEITER'), {self.m_heim.id})
        self.assertEqual(self._ids('AUSRICHTER'), {self.m_heim.id, self.m_gast.id})

    def test_zwei_requests_mit_verschiedenen_rollen_ohne_leck(self):
        self.assertEqual(self._ids('SPORTLEITER'), {self.m_heim.id})
        self.assertEqual(self._ids('AUSRICHTER'), {self.m_heim.id, self.m_gast.id})
        self.assertEqual(self._ids('SPORTLEITER'), {self.m_heim.id})


class LigaleiterKombinationTests(RollenAuthBase):
    """Ligaleiter+Sportleiter: Region-Scope nur in der Rolle LIGALEITER, eigener Verein nur als SPORTLEITER."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.eigen = self.make_verein(region=self.region, name='Eigen', identifier='eigen1')
        self.andere = self.make_verein(region=self.region, name='Andere', identifier='andere1')
        self.m_eigen = self.make_mitglied(self.eigen, 'Erika', 'Eigen')
        self.m_andere = self.make_mitglied(self.andere, 'Anton', 'Andere')
        self.user = self.user_mit('lsl', 'Ligaleiter', 'Sportleiter')
        self.user.zugeordnete_vereine.add(self.eigen)
        liga = self.make_liga(region=self.region)
        liga.verantwortlicher = self.user
        liga.save()

    def _ids(self, rolle):
        r = self.req('get', MITGLIEDER_URL, self.user, rolle)
        self.assertEqual(r.status_code, 200)
        return {m['id'] for m in r.json()}

    def test_als_sportleiter_nur_eigener_verein(self):
        self.assertEqual(self._ids('SPORTLEITER'), {self.m_eigen.id})

    def test_als_ligaleiter_region_scope_statt_eigener_verein(self):
        self.assertEqual(self._ids('LIGALEITER'), {self.m_andere.id, self.m_eigen.id})


class LigaZustaendigkeitJeRolleTests(RollenAuthBase):
    """Security-Review #111 (M1): die Liga-Zuständigkeit (Liga.verantwortlicher) gilt nur in der
    Ligaleiter-Rolle, nicht in einer anderen aktiven Rolle desselben Users."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.liga = self.make_liga(region=self.region)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)
        self.tag = self.make_wettkampftag(self.veranstaltung)
        self.user = self.user_mit('lsa', 'Ligaleiter', 'Sportleiter', 'Ausrichter')
        self.liga.verantwortlicher = self.user
        self.liga.save()

    def _patch(self, rolle):
        return self.req('patch', f'/api/veranstaltungen/{self.veranstaltung.id}', self.user, rolle,
                        {'name': 'Neu'})

    def test_veranstaltung_patch_nur_als_ligaleiter(self):
        self.assertEqual(self._patch('SPORTLEITER').status_code, 403)
        self.assertEqual(self._patch('AUSRICHTER').status_code, 403)
        self.assertEqual(self._patch('LIGALEITER').status_code, 200)
        self.assertEqual(self._patch(None).status_code, 200)

    def test_wettkampftag_token_nur_als_ligaleiter(self):
        url = f'/api/wettkampftage/{self.tag.id}/token'
        self.assertEqual(self.req('post', url, self.user, 'SPORTLEITER').status_code, 403)
        self.assertEqual(self.req('post', url, self.user, 'AUSRICHTER').status_code, 403)
        self.assertEqual(self.req('post', url, self.user, 'LIGALEITER').status_code, 200)

    def test_wettkampftag_loeschen_nur_als_ligaleiter(self):
        url = f'/api/wettkampftage/{self.tag.id}'
        self.assertEqual(self.req('delete', url, self.user, 'SPORTLEITER').status_code, 403)
        self.assertEqual(self.req('delete', url, self.user, 'LIGALEITER').status_code, 204)

    def test_admin_als_ligaleiter_hat_zustaendigkeit_nur_fuer_eigene_ligen(self):
        staff = self.make_staff()
        url = f'/api/veranstaltungen/{self.veranstaltung.id}'
        self.assertEqual(self.req('patch', url, staff, 'LIGALEITER', {'name': 'X'}).status_code, 403)
        self.assertEqual(self.req('patch', url, staff, 'ADMIN', {'name': 'X'}).status_code, 200)


class MeMitAktiverRolleTests(RollenAuthBase):
    """Issue #112: /auth/me und /auth/profile spiegeln mit Header nur die aktive Rolle wider."""

    def test_me_mit_header_nur_rechte_der_rolle(self):
        user = self.user_mit('sa', 'Sportleiter', 'Ausrichter')
        ohne = self.req('get', '/api/auth/me', user).json()
        mit = self.req('get', '/api/auth/me', user, 'SPORTLEITER').json()
        self.assertIn('wettkampf.run_wettkampftag', ohne['permissions'])
        self.assertNotIn('wettkampf.run_wettkampftag', mit['permissions'])
        self.assertIn('vereinsverwaltung.manage_own_verein', mit['permissions'])
        self.assertEqual(mit['groups'], ['Sportleiter'])
        self.assertEqual(mit['rollen'], ['SPORTLEITER', 'AUSRICHTER'])  # unverändert

    def test_me_admin_als_ligaleiter_ohne_staff(self):
        staff = self.make_staff()
        mit = self.req('get', '/api/auth/me', staff, 'LIGALEITER').json()
        self.assertFalse(mit['is_staff'])
        self.assertEqual(mit['groups'], ['Ligaleiter'])
        self.assertEqual(mit['rollen'], ['ADMIN', 'LIGALEITER', 'SPORTLEITER', 'AUSRICHTER'])
        self.assertTrue(self.req('get', '/api/auth/me', staff, 'ADMIN').json()['is_staff'])

    def test_me_eigene_gruppen_bleiben(self):
        user = self.user_mit('sa', 'Sportleiter', 'Ausrichter')
        user.groups.add(Group.objects.create(name='Redaktion'))
        mit = self.req('get', '/api/auth/me', user, 'AUSRICHTER').json()
        self.assertEqual(sorted(mit['groups']), ['Ausrichter', 'Redaktion'])

    def test_me_nicht_gehaltene_rolle_403_unbekannte_422(self):
        user = self.user_mit('s', 'Sportleiter')
        self.assertEqual(self.req('get', '/api/auth/me', user, 'LIGALEITER').status_code, 403)
        self.assertEqual(self.req('get', '/api/auth/me', user, 'GOTT').status_code, 422)

    def test_profile_antwort_spiegelt_aktive_rolle(self):
        user = self.user_mit('sa', 'Sportleiter', 'Ausrichter')
        r = self.req('patch', '/api/auth/profile', user, 'SPORTLEITER', {'nur_neue_nachrichten': True})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('wettkampf.run_wettkampftag', r.json()['permissions'])
        user.refresh_from_db()
        self.assertTrue(user.groups.filter(name='Ausrichter').exists())  # DB unverändert


class RefreshFromDbTests(BaseAPITestCase):
    def test_refresh_from_db_gesperrt(self):
        eff = effektiver_user(self.make_staff(), 'LIGALEITER')
        with self.assertRaises(RuntimeError):
            eff.refresh_from_db()
        self.assertFalse(eff.is_staff)


class HeaderValidierungTests(RollenAuthBase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.verein = self.make_verein(region=self.region, name='V', identifier='v1')
        self.user = self.user_mit('sl', 'Sportleiter')
        self.user.zugeordnete_vereine.add(self.verein)

    def test_unauthenticated_401_mit_header(self):
        self.assertEqual(self.req('get', '/api/vereine', None, 'SPORTLEITER').status_code, 401)

    def test_nicht_gehaltene_rolle_403(self):
        for rolle in ('LIGALEITER', 'AUSRICHTER', 'ADMIN'):
            self.assertEqual(self.req('get', '/api/vereine', self.user, rolle).status_code, 403, rolle)

    def test_unbekannter_key_422(self):
        self.assertEqual(self.req('get', '/api/vereine', self.user, 'GOTT').status_code, 422)

    def test_gehaltene_rolle_200(self):
        self.assertEqual(self.req('get', '/api/vereine', self.user, 'SPORTLEITER').status_code, 200)

    def test_rollen_endpoints_ignorieren_header(self):
        """Plain JWTAuth: auch ein ungültiger Header sperrt den User nicht aus."""
        self.assertEqual(self.req('get', '/api/auth/rollen', self.user, 'GOTT').status_code, 200)
        r = self.req('put', '/api/auth/aktive-rolle', self.user, 'LIGALEITER', {'rolle': 'SPORTLEITER'})
        self.assertEqual(r.status_code, 200)


class AdminAlsRolleTests(RollenAuthBase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()

    def test_admin_ohne_header_behaelt_staff_rechte(self):
        self.assertEqual(self.req('get', '/api/users', self.staff).status_code, 200)

    def test_admin_header_admin_behaelt_staff_rechte(self):
        self.assertEqual(self.req('get', '/api/users', self.staff, 'ADMIN').status_code, 200)

    def test_admin_als_ligaleiter_verliert_staff_rechte(self):
        self.assertEqual(self.req('get', '/api/users', self.staff, 'LIGALEITER').status_code, 403)

    def test_admin_als_ligaleiter_sieht_nur_eigene_zuordnung(self):
        fremde_liga = self.make_liga()
        eigene_liga = self.make_liga(name='Eigene Liga')
        eigene_liga.verantwortlicher = self.staff
        eigene_liga.save()
        ids = lambda rolle: {  # noqa: E731
            li['id'] for li in self.req('get', '/api/ligen', self.staff, rolle).json()
        }
        self.assertIn(fremde_liga.id, ids(None))
        self.assertEqual(ids('LIGALEITER'), {eigene_liga.id})

    def test_db_user_wird_nicht_veraendert(self):
        self.req('get', '/api/users', self.staff, 'LIGALEITER')
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.is_staff)
        self.assertEqual(self.req('get', '/api/users', self.staff).status_code, 200)


class EffektiverUserTests(BaseAPITestCase):
    def test_save_gesperrt_und_original_unberuehrt(self):
        staff = self.make_staff()
        eff = effektiver_user(staff, 'LIGALEITER')
        self.assertFalse(eff.is_staff)
        self.assertTrue(staff.is_staff)
        with self.assertRaises(RuntimeError):
            eff.save()
        staff.refresh_from_db()
        self.assertTrue(staff.is_staff)

    def test_permission_methoden_liefern_exakt_die_rollenrechte(self):
        staff = self.make_staff()
        eff = effektiver_user(staff, 'AUSRICHTER')
        self.assertTrue(eff.has_perm('wettkampf.run_wettkampftag'))
        self.assertFalse(eff.has_perm('wettkampf.delete_liga'))
        self.assertTrue(eff.has_perms(['wettkampf.run_wettkampftag', 'wettkampf.view_liga']))
        self.assertFalse(eff.has_perms(['wettkampf.run_wettkampftag', 'wettkampf.delete_liga']))
        self.assertTrue(eff.has_module_perms('wettkampf'))
        self.assertFalse(eff.has_module_perms('auth'))
        self.assertEqual(eff.get_all_permissions(), eff.get_group_permissions())
        self.assertNotIn('has_perm', staff.__dict__)  # Original nicht überschrieben


class JWTAuthGuardTests(SimpleTestCase):
    """Kein Endpoint darf versehentlich plain `JWTAuth()` nutzen (sonst wird die aktive Rolle
    dort ignoriert). Ausnahme: die Self-Service-Endpoints in accounts/api.py."""

    ERLAUBT = {'accounts/api.py'}

    def test_kein_plain_jwtauth_ausserhalb_der_allowlist(self):
        root = Path(__file__).resolve().parents[2]
        treffer = []
        for pfad in root.rglob('*.py'):
            rel = pfad.relative_to(root).as_posix()
            if rel.startswith('.venv') or '/tests/' in rel or rel in self.ERLAUBT:
                continue
            if re.search(r'(?<!Rollen)JWTAuth\(', pfad.read_text()):
                treffer.append(rel)
        self.assertEqual(treffer, [])
