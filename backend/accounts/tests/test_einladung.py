"""Tests für das Benutzer-Einladungssystem."""
from django.core import mail
from django.test import override_settings

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import VereinsEinladung

EINLADEN_URL = '/api/vereine/{}/einladen'
EINLADUNG_URL = '/api/auth/einladung/{}'
REGISTRIEREN_URL = '/api/auth/einladung/{}/registrieren'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EinladenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Test', identifier='tvtest99')
        self.ligaleiter = self._make_ligaleiter()

    def _make_ligaleiter(self):
        from wettkampf.models import Liga
        user = self.make_user('ligaleiter')
        user = self.grant(user, 'change_liga', 'add_verein', 'change_verein')
        Liga.objects.create(
            name='Testliga', region=self.region,
            disziplin=self.make_disziplin(), verantwortlicher=user,
        )
        return user

    def _einladen(self, email, rolle='Sportleiter', user=None):
        return self.post_json(
            EINLADEN_URL.format(self.verein.id),
            {'email': email, 'rolle': rolle},
            user=user or self.staff,
        )

    # ── Neue Benutzer (nicht vorhanden) ──────────────────────────────────────

    def test_einladen_neuer_user_sendet_mail(self):
        r = self._einladen('neu@example.de')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['status'], 'eingeladen')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('neu@example.de', mail.outbox[0].to)

    def test_einladung_token_wird_angelegt(self):
        self._einladen('token@example.de')
        self.assertTrue(VereinsEinladung.objects.filter(email='token@example.de', verein=self.verein).exists())

    def test_einladung_erneut_sendet_neue_mail_ohne_duplikat(self):
        """Zweite Einladung an gleiche E-Mail überschreibt den Token (update_or_create)."""
        self._einladen('dup@example.de')
        self._einladen('dup@example.de')
        self.assertEqual(VereinsEinladung.objects.filter(email='dup@example.de').count(), 1)
        self.assertEqual(len(mail.outbox), 2)

    def test_einladung_erneut_erneuert_abgelaufenen_token(self):
        """Regressionstest: Re-Invite nach Ablauf des ersten Links muss einen neuen,
        gültigen Token erzeugen — nicht denselben abgelaufenen Token erneut verschicken."""
        from datetime import timedelta

        from django.utils import timezone

        self._einladen('abgelaufen@example.de')
        alte_einladung = VereinsEinladung.objects.get(email='abgelaufen@example.de')
        alter_token = alte_einladung.token
        alte_einladung.erstellt_am = timezone.now() - timedelta(days=8)
        alte_einladung.save(update_fields=['erstellt_am'])

        self._einladen('abgelaufen@example.de')

        neue_einladung = VereinsEinladung.objects.get(email='abgelaufen@example.de')
        self.assertNotEqual(neue_einladung.token, alter_token)
        self.assertTrue(neue_einladung.ist_abgelaufen() is False)

        r = self.get(f'/api/auth/einladung/{neue_einladung.token}')
        self.assertEqual(r.status_code, 200)

        # Alter Token darf nicht mehr existieren (Zeile wurde ersetzt, nicht dupliziert):
        r_alt = self.get(f'/api/auth/einladung/{alter_token}')
        self.assertEqual(r_alt.status_code, 404)

    # ── Bestehende Benutzer ───────────────────────────────────────────────────

    def test_einladen_bestehender_user_ordnet_zu(self):
        existing = self.make_user('existing', email='exists@example.de')
        r = self._einladen('exists@example.de')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['status'], 'zugeordnet')
        self.assertIn(existing, self.verein.mitarbeiter.all())
        self.assertEqual(len(mail.outbox), 0)  # keine Mail nötig

    def test_einladen_bestehender_user_bekommt_rolle(self):
        from django.contrib.auth.models import Group
        existing = self.make_user('withgroup', email='withgroup@example.de')
        Group.objects.get_or_create(name='Sportleiter')
        self._einladen('withgroup@example.de', rolle='Sportleiter')
        existing.refresh_from_db()
        self.assertIn('Sportleiter', [g.name for g in existing.groups.all()])

    # ── Berechtigungen ────────────────────────────────────────────────────────

    def test_einladen_unauthenticated_rejected(self):
        r = self.post_json(EINLADEN_URL.format(self.verein.id), {'email': 'x@x.de', 'rolle': 'Sportleiter'})
        self.assertEqual(r.status_code, 401)

    def test_einladen_regular_user_forbidden(self):
        other = self.make_user('nobody')
        r = self._einladen('x@x.de', user=other)
        self.assertEqual(r.status_code, 403)

    def test_einladen_ligaleiter_in_region_ok(self):
        r = self._einladen('ll@example.de', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_einladen_ligaleiter_outside_region_forbidden(self):
        other_region = self.make_region('Andere Region')
        fremder_verein = self.make_verein(region=other_region, name='TV Fremd', identifier='tvfrmdll')
        r = self.post_json(
            EINLADEN_URL.format(fremder_verein.id),
            {'email': 'x@x.de', 'rolle': 'Sportleiter'},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_einladen_ungueltige_rolle(self):
        r = self._einladen('x@x.de', rolle='Admin')
        self.assertEqual(r.status_code, 400)

    def test_einladen_verein_not_found(self):
        r = self.post_json('/api/vereine/999999/einladen', {'email': 'x@x.de', 'rolle': 'Sportleiter'}, user=self.staff)
        self.assertEqual(r.status_code, 404)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EinladungTokenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Token', identifier='tvtoken1')
        self.einladung = VereinsEinladung.objects.create(
            verein=self.verein, email='invited@example.de',
            rolle='Sportleiter', eingeladen_von=self.staff,
        )

    def test_get_einladung_valid(self):
        r = self.get(f'/api/auth/einladung/{self.einladung.token}')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['email'], 'invited@example.de')
        self.assertEqual(data['rolle'], 'Sportleiter')
        self.assertEqual(data['verein_name'], 'TV Token')

    def test_get_einladung_invalid_token(self):
        r = self.get('/api/auth/einladung/00000000-0000-0000-0000-000000000000')
        self.assertEqual(r.status_code, 404)

    def test_get_einladung_malformed_token(self):
        r = self.get('/api/auth/einladung/not-a-uuid')
        self.assertEqual(r.status_code, 404)

    def test_get_einladung_abgelaufen(self):
        from datetime import timedelta
        from django.utils import timezone
        abgelaufen = VereinsEinladung.objects.create(
            verein=self.verein, email='old@example.de',
            rolle='Ausrichter', eingeladen_von=self.staff,
        )
        abgelaufen.erstellt_am = timezone.now() - timedelta(days=8)
        abgelaufen.save(update_fields=['erstellt_am'])
        r = self.get(f'/api/auth/einladung/{abgelaufen.token}')
        self.assertEqual(r.status_code, 410)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RegistrierenViaEinladungTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import Group
        Group.objects.get_or_create(name='Sportleiter')
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Reg', identifier='tvreg01')
        self.einladung = VereinsEinladung.objects.create(
            verein=self.verein, email='newuser@example.de',
            rolle='Sportleiter', eingeladen_von=self.staff,
        )

    def _registrieren(self, token, username='newuser', password='Sicher!Pass123'):
        return self.post_json(
            f'/api/auth/einladung/{token}/registrieren',
            {'username': username, 'password': password, 'password_confirm': password},
        )

    def test_registrieren_erstellt_user(self):
        from django.contrib.auth import get_user_model
        r = self._registrieren(self.einladung.token)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(get_user_model().objects.filter(username='newuser').exists())

    def test_registrieren_ordnet_verein_zu(self):
        self._registrieren(self.einladung.token)
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.get(username='newuser')
        self.assertIn(user, self.verein.mitarbeiter.all())

    def test_registrieren_setzt_email_aus_einladung(self):
        from django.contrib.auth import get_user_model
        self._registrieren(self.einladung.token)
        user = get_user_model().objects.get(username='newuser')
        self.assertEqual(user.email, 'newuser@example.de')

    def test_registrieren_vergibt_rolle(self):
        self._registrieren(self.einladung.token)
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.get(username='newuser')
        self.assertIn('Sportleiter', [g.name for g in user.groups.all()])

    def test_registrieren_loescht_einladung(self):
        token = self.einladung.token
        self._registrieren(token)
        self.assertFalse(VereinsEinladung.objects.filter(token=token).exists())

    def test_registrieren_invalid_token(self):
        r = self._registrieren('00000000-0000-0000-0000-000000000000')
        self.assertEqual(r.status_code, 404)

    def test_registrieren_username_taken(self):
        self.make_user('newuser')
        r = self._registrieren(self.einladung.token)
        self.assertEqual(r.status_code, 400)

    def test_registrieren_username_taken_case_insensitive(self):
        self.make_user('NewUser')
        r = self._registrieren(self.einladung.token, username='newuser')
        self.assertEqual(r.status_code, 400)

    def test_registrieren_username_mit_leerzeichen_abgelehnt(self):
        r = self._registrieren(self.einladung.token, username='new user')
        self.assertEqual(r.status_code, 422)

    def test_registrieren_passwoerter_ungleich(self):
        r = self.post_json(
            f'/api/auth/einladung/{self.einladung.token}/registrieren',
            {'username': 'testuser', 'password': 'Sicher!Pass123', 'password_confirm': 'anders'},
        )
        self.assertEqual(r.status_code, 422)
