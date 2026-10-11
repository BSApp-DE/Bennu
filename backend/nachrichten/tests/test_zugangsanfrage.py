"""Tests für die öffentliche Zugangsanfrage Ligaleiter (Issue #95)."""
from django.core import mail
from django.core.cache import cache
from django.test import override_settings

from accounts.tests.test_captcha import loese
from nachrichten.models import Nachricht
from tests_base import BaseAPITestCase

URL = '/api/public/zugang-anfragen'
CAPTCHA_URL = '/api/public/zugang-anfragen/captcha'


@override_settings(
    ALLOW_REGISTRATION=False,
    REGISTER_CAPTCHA_ENABLED=True,
    REGISTER_CAPTCHA_DIFFICULTY=8,
    REGISTER_CAPTCHA_MIN_SECONDS=0,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class ZugangAnfrageTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.admin1 = self.make_staff('admin1')
        self.admin2 = self.make_staff('admin2')
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)

    # ── Helfer ────────────────────────────────────────────────────────────────

    def challenge(self) -> dict:
        r = self.client.get(CAPTCHA_URL)
        self.assertEqual(r.status_code, 200)
        return r.json()

    def solution(self, challenge=None, **overrides) -> dict:
        c = challenge or self.challenge()
        sol = {k: c[k] for k in ('salt', 'difficulty', 'issued_at', 'expires_at', 'signature')}
        sol['nonce'] = loese(c)
        sol.update(overrides)
        return sol

    def payload(self, captcha='auto', **overrides) -> dict:
        data = {
            'name': 'Erika Muster',
            'email': 'erika@example.org',
            'telefon': '+49 (0) 170 / 123-456',
            'region': 'Bayern',
            'uebergeordnete_liga_id': self.liga.id,
            'nachricht': '<p>Ich bin die <strong>neue</strong> Ligaleiterin.</p>',
        }
        data['captcha'] = self.solution() if captcha == 'auto' else captcha
        data.update(overrides)
        return data

    def senden(self, **kw):
        return self.client.post(URL, data=self.payload(**kw), content_type='application/json')

    # ── Happy-Path ────────────────────────────────────────────────────────────

    def test_ohne_login_erreichbar_und_unabhaengig_von_allow_registration(self):
        r = self.senden()
        self.assertEqual(r.status_code, 204)  # kein 401/403 trotz ALLOW_REGISTRATION=False

    def test_jeder_aktive_admin_erhaelt_genau_eine_nachricht(self):
        self.senden()
        nachrichten = Nachricht.objects.all()
        self.assertEqual(nachrichten.count(), 2)
        self.assertEqual(
            {n.empfaenger_id for n in nachrichten}, {self.admin1.id, self.admin2.id}
        )
        for n in nachrichten:
            self.assertIsNone(n.sender)
            self.assertEqual(n.betreff, 'Anfrage Ligaleiter-Zugang: Erika Muster')
            for erwartet in ('Erika Muster', 'erika@example.org', '+49 (0) 170 / 123-456',
                             'Bayern', self.liga.name, '<strong>neue</strong> Ligaleiterin'):
                self.assertIn(erwartet, n.text)

    def test_gemeinsame_broadcast_gruppe_bei_mehreren_admins(self):
        self.senden()
        gruppen = set(Nachricht.objects.values_list('broadcast_gruppe', flat=True))
        self.assertEqual(len(gruppen), 1)
        self.assertIsNotNone(gruppen.pop())

    def test_einzelner_admin_ohne_broadcast_gruppe(self):
        self.admin2.is_active = False
        self.admin2.save()
        self.senden()
        n = Nachricht.objects.get()
        self.assertEqual(n.empfaenger_id, self.admin1.id)
        self.assertIsNone(n.broadcast_gruppe)

    def test_ohne_telefon_und_liga(self):
        r = self.senden(telefon=None, uebergeordnete_liga_id=None)
        self.assertEqual(r.status_code, 204)
        text = Nachricht.objects.first().text
        self.assertIn('<strong>Telefon:</strong> -', text)
        self.assertIn('Keine übergeordnete Liga', text)

    def test_leeres_telefon_gilt_als_nicht_angegeben(self):
        self.assertEqual(self.senden(telefon='   ').status_code, 204)

    def test_kein_admin_vorhanden_kein_fehler(self):
        from django.contrib.auth import get_user_model
        get_user_model().objects.filter(is_staff=True).delete()
        self.assertEqual(self.senden().status_code, 204)
        self.assertEqual(Nachricht.objects.count(), 0)

    def test_inaktive_und_nicht_staff_user_bekommen_nichts(self):
        self.admin2.is_active = False
        self.admin2.save()
        normal = self.make_user('normal')
        self.senden()
        self.assertFalse(Nachricht.objects.filter(empfaenger=normal).exists())
        self.assertFalse(Nachricht.objects.filter(empfaenger=self.admin2).exists())
        self.assertEqual(Nachricht.objects.count(), 1)

    def test_mail_enthaelt_nie_den_nachrichtentext(self):
        from nachrichten.models import Benachrichtigungseinstellung
        for admin in (self.admin1, self.admin2):
            Benachrichtigungseinstellung.objects.update_or_create(
                user=admin, defaults={'intervall': 'SOFORT'},
            )
        self.senden(nachricht='<p>Geheimwort42</p>')
        self.assertTrue(mail.outbox)
        for m in mail.outbox:
            self.assertNotIn('Geheimwort42', m.body)
            self.assertNotIn('erika@example.org', m.body)

    # ── Sicherheit: Eingaben ──────────────────────────────────────────────────

    def test_html_in_nachricht_wird_bereinigt(self):
        self.senden(nachricht='<p>ok</p><script>alert(1)</script><img src=x onerror=1><a href="http://x">l</a>')
        text = Nachricht.objects.first().text
        self.assertNotIn('<script', text)
        self.assertNotIn('<img', text)
        self.assertNotIn('<a ', text)
        self.assertIn('ok', text)

    def test_einzeiler_felder_werden_escapt(self):
        self.senden(name='<b>Evil</b>', region='<a href="http://x">R</a>')
        text = Nachricht.objects.first().text
        self.assertNotIn('<b>Evil</b>', text)
        self.assertNotIn('<a href', text)
        self.assertIn('&lt;b&gt;Evil&lt;/b&gt;', text)

    # ── Validierung (422) ─────────────────────────────────────────────────────

    def test_validierung_422(self):
        faelle = {
            'name leer': {'name': '   '},
            'name zu lang': {'name': 'x' * 101},
            'name mit Zeilenumbruch': {'name': 'Erika\nMuster'},
            'email ungültig': {'email': 'kein-mail'},
            'email mit Zeilenumbruch': {'email': 'a@b.de\nBcc: x@y.de'},
            'telefon ungültig': {'telefon': 'abc'},
            'telefon zu lang': {'telefon': '1' * 31},
            'region leer': {'region': ''},
            'region zu lang': {'region': 'x' * 101},
            'region mit Zeilenumbruch': {'region': 'Bay\r\nern'},
            'nachricht leer': {'nachricht': ''},
            'nachricht nur Tags': {'nachricht': '<p> </p>'},
            'nachricht nur Script': {'nachricht': '<script>x</script>'},
            'nachricht zu lang': {'nachricht': '<p>' + 'a' * 2001 + '</p>'},
        }
        for beschreibung, override in faelle.items():
            r = self.senden(**override)
            self.assertEqual(r.status_code, 422, beschreibung)
        self.assertEqual(Nachricht.objects.count(), 0)

    def test_pflichtfelder_fehlen_422(self):
        for feld in ('name', 'email', 'region', 'nachricht'):
            data = self.payload()
            del data[feld]
            r = self.client.post(URL, data=data, content_type='application/json')
            self.assertEqual(r.status_code, 422, feld)

    def test_grenzwerte_gueltig(self):
        r = self.senden(name='x' * 100, region='y' * 100, telefon='1' * 30,
                        nachricht='<p>' + 'a' * 2000 + '</p>')
        self.assertEqual(r.status_code, 204)

    def test_unbekannte_liga_404(self):
        self.assertEqual(self.senden(uebergeordnete_liga_id=99999).status_code, 404)
        self.assertEqual(Nachricht.objects.count(), 0)

    # ── Captcha ───────────────────────────────────────────────────────────────

    def test_captcha_endpoint_unabhaengig_von_allow_registration(self):
        r = self.client.get(CAPTCHA_URL)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['enabled'])
        self.assertEqual(self.client.get('/api/auth/captcha').status_code, 403)  # unverändert

    def test_captcha_fehlt_400(self):
        r = self.senden(captcha=None)
        self.assertEqual(r.status_code, 400)

    def test_captcha_falsche_loesung_400(self):
        c = self.challenge()
        # Nonce ohne führende Null-Bits (Proof-of-Work nicht erfüllt) — gesucht, nicht geraten
        import hashlib
        nonce = next(
            str(n) for n in range(1000)
            if hashlib.sha256(f"{c['salt']}{n}".encode()).digest()[0] >= 0x80
        )
        sol = self.solution(c, nonce=nonce)
        self.assertEqual(self.senden(captcha=sol).status_code, 400)

    def test_captcha_gefaelschte_signatur_400(self):
        sol = self.solution(signature='0' * 64)
        self.assertEqual(self.senden(captcha=sol).status_code, 400)

    def test_honeypot_befuellt_400(self):
        self.assertEqual(self.senden(website='http://spam.example').status_code, 400)
        self.assertEqual(Nachricht.objects.count(), 0)

    def test_replay_einer_geloesten_aufgabe_400(self):
        sol = self.solution()
        self.assertEqual(self.senden(captcha=sol).status_code, 204)
        self.assertEqual(self.senden(captcha=sol).status_code, 400)

    @override_settings(REGISTER_CAPTCHA_ENABLED=False)
    def test_captcha_deaktiviert_kein_captcha_noetig(self):
        self.assertFalse(self.client.get(CAPTCHA_URL).json()['enabled'])
        self.assertEqual(self.senden(captcha=None).status_code, 204)

    @override_settings(REGISTER_CAPTCHA_ENABLED=False)
    def test_honeypot_greift_auch_ohne_captcha(self):
        self.assertEqual(self.senden(captcha=None, website='x').status_code, 400)

    # ── Rate-Limit ────────────────────────────────────────────────────────────

    def test_rate_limit_429_nach_fuenf_anfragen(self):
        for _ in range(5):
            self.assertEqual(self.senden().status_code, 204)
        self.assertEqual(self.senden().status_code, 429)
        self.assertEqual(Nachricht.objects.count(), 5 * 2)

    def test_fehlgeschlagene_anfragen_zaehlen_zum_rate_limit(self):
        for _ in range(5):
            self.assertEqual(self.senden(captcha=None).status_code, 400)
        self.assertEqual(self.senden().status_code, 429)

    def test_rate_limit_gewinnt_vor_captcha_pruefung(self):
        for _ in range(5):
            self.senden(captcha=None)
        self.assertEqual(self.senden(captcha=None).status_code, 429)

    def test_rate_limit_ist_pro_ip(self):
        for _ in range(5):
            self.senden()
        r = self.client.post(
            URL, data=self.payload(), content_type='application/json', REMOTE_ADDR='10.9.9.9',
        )
        self.assertEqual(r.status_code, 204)

    def test_captcha_challenge_rate_limit(self):
        for _ in range(30):
            self.assertEqual(self.client.get(CAPTCHA_URL).status_code, 200)
        self.assertEqual(self.client.get(CAPTCHA_URL).status_code, 429)
