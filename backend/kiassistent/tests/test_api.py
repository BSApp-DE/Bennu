import datetime
from decimal import Decimal
from unittest import mock

from django.core.cache import cache
from django.utils import timezone

from kiassistent.client import ChatErgebnis, KiFehler
from kiassistent.models import KiNutzung
from kiassistent.tests.helpers import KI_ENV, ki_settings
from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung

STATUS = '/api/ki/status'
URL = '/api/ki/liga-bericht-entwurf'
ROLLE = 'HTTP_X_ACTIVE_ROLE'
KEY = KI_ENV['KI_API_KEY']
ANTWORT = 'TEASER: Zwei Teams teilen sich die Spitze.\n\n# Spannender Auftakt\n\nEin **starker** Tag.'


def ok(text=ANTWORT, i=1000, o=500):
    return ChatErgebnis(text=text, input_tokens=i, output_tokens=o)


class KiApiBase(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.liga_a = self.make_liga('Liga A')
        self.liga_b = self.make_liga('Liga B')
        self.va_a = self.make_veranstaltung('VA A', liga=self.liga_a, sportjahr=2026, phase=2)
        self.va_b = self.make_veranstaltung('VA B', liga=self.liga_b, sportjahr=2026, phase=2)
        self.tag_a = self.make_wettkampftag(self.va_a, tag=1)
        self.tag_b = self.make_wettkampftag(self.va_b, tag=1)
        self.admin = self.make_staff('adm_ki')
        self.leiter_a = self.grant(self.make_user('leiter_a_ki'), 'change_liga')
        self.liga_a.verantwortlicher = self.leiter_a
        self.liga_a.save()
        self.co_a = self.grant(self.make_user('co_a_ki'), 'change_liga')
        self.liga_a.co_verantwortliche.add(self.co_a)
        self.leiter_b = self.grant(self.make_user('leiter_b_ki'), 'change_liga')
        self.liga_b.verantwortlicher = self.leiter_b
        self.liga_b.save()
        self.sport = self.grant(self.make_user('sport_ki'), 'manage_own_verein')
        self.ausrichter = self.grant(self.make_user('aus_ki'), 'run_wettkampftag')

    def body(self, **kw):
        data = {'liga_id': self.liga_a.id, 'wettkampftag_id': self.tag_a.id,
                'stil': 'lebendig', 'umfang': 'mittel'}
        data.update(kw)
        return data

    def post(self, user=None, **kw):
        return self.post_json(URL, self.body(**kw), user)


@ki_settings()
class StatusTests(KiApiBase):

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.client.get(STATUS).status_code, 401)

    def test_andere_rollen_403(self):
        for user in (self.sport, self.ausrichter, self.make_user('plain_ki')):
            self.assertEqual(self.get(STATUS, user).status_code, 403)

    def test_ligaleiter_und_admin_sehen_budget_und_optionen(self):
        for user in (self.leiter_a, self.co_a, self.admin):
            r = self.get(STATUS, user)
            self.assertEqual(r.status_code, 200)
            data = r.json()
            self.assertTrue(data['enabled'])
            self.assertEqual(data['budget_einheit'], 'eur')
            self.assertEqual((data['budget_gesamt'], data['budget_verbraucht'], data['budget_rest']),
                             (1.0, 0.0, 1.0))
            self.assertEqual(data['periode'], 'monat')
            self.assertIn('periode_ende', data)
            self.assertEqual({s['key'] for s in data['stile']},
                             {'sachlich', 'lebendig', 'locker-humorvoll', 'vorschau-fokus'})
            self.assertEqual({u['key'] for u in data['umfaenge']}, {'kurz', 'mittel', 'lang'})

    def test_verbrauch_nur_des_eigenen_users(self):
        KiNutzung.objects.create(user=self.leiter_a, status='ok', kosten_eur=Decimal('0.25'))
        KiNutzung.objects.create(user=self.co_a, status='ok', kosten_eur=Decimal('0.60'))
        data = self.get(STATUS, self.leiter_a).json()
        self.assertEqual((data['budget_verbraucht'], data['budget_rest']), (0.25, 0.75))

    def test_token_modus(self):
        with ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='1000'):
            KiNutzung.objects.create(user=self.leiter_a, status='ok', input_tokens=300, output_tokens=100)
            data = self.get(STATUS, self.leiter_a).json()
            self.assertEqual(data['budget_einheit'], 'tokens')
            self.assertEqual((data['budget_gesamt'], data['budget_verbraucht'], data['budget_rest']),
                             (1000.0, 400.0, 600.0))

    def test_deaktiviert_liefert_enabled_false_ohne_details(self):
        for key in ('KI_BASE_URL', 'KI_API_KEY', 'KI_MODELL', 'KI_BUDGET_EUR'):
            with self.subTest(key), ki_settings(**{key: ''}):
                r = self.get(STATUS, self.leiter_a)
                self.assertEqual(r.status_code, 200)
                self.assertFalse(r.json()['enabled'])
                self.assertIsNone(r.json()['budget_rest'])
                self.assertNotIn(KEY, r.content.decode())

    def test_aktive_rolle_sportleiter_sperrt_status(self):
        user = self.grant(self.make_user('ll_sp_ki'), 'change_liga', 'manage_own_verein')
        self.liga_a.co_verantwortliche.add(user)
        r = self.client.get(STATUS, **self.auth(user), **{ROLLE: 'SPORTLEITER'})
        self.assertEqual(r.status_code, 403)


@ki_settings()
class EntwurfTests(KiApiBase):

    def setUp(self):
        super().setUp()
        patcher = mock.patch('kiassistent.api.chat_completion', return_value=ok())
        self.chat = patcher.start()
        self.addCleanup(patcher.stop)

    # ── Erfolg ────────────────────────────────────────────────────────────────

    def test_erfolg_html_teaser_und_verbrauch(self):
        r = self.post(self.leiter_a, hinweise='  Nette Halle  ', archiv=True, stilbeispiele=True)
        self.assertEqual(r.status_code, 200, r.content)
        data = r.json()
        self.assertEqual(data['teaser'], 'Zwei Teams teilen sich die Spitze.')
        self.assertEqual(data['titel'], 'Spannender Auftakt')
        self.assertNotIn('Spannender Auftakt', data['text_html'])
        self.assertIn('<strong>starker</strong>', data['text_html'])
        self.assertNotIn('TEASER', data['text_html'])
        self.assertEqual((data['input_tokens'], data['output_tokens']), (1000, 500))
        self.assertEqual(data['budget_einheit'], 'eur')
        # 1000 * 1 + 500 * 2 pro Mio = 0.002 EUR
        self.assertAlmostEqual(data['budget_rest'], 1.0 - 0.002, places=4)
        n = KiNutzung.objects.get()
        self.assertEqual((n.user_id, n.liga_id, n.status), (self.leiter_a.id, self.liga_a.id, 'ok'))
        self.assertEqual((n.input_tokens, n.output_tokens, n.kosten_eur), (1000, 500, Decimal('0.002000')))

    def test_antwort_wird_bereinigt(self):
        self.chat.return_value = ok('TEASER: T\n\n## Titel\n\n<script>alert(1)</script>[x](javascript:y) Text')
        data = self.post(self.admin).json()
        for verboten in ('<script', 'alert(1)', 'javascript', '<a'):
            self.assertNotIn(verboten, data['text_html'])

    def test_fehlender_teaser_liefert_leeren_teaser_und_artikel(self):
        self.chat.return_value = ok('## Titel\n\nText ohne Teaser.')
        r = self.post(self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['teaser'], '')
        self.assertIn('Text ohne Teaser.', r.json()['text_html'])

    def test_langer_teaser_wird_gekuerzt(self):
        self.chat.return_value = ok('TEASER: ' + 'wort ' * 100 + '\n\n## T\n\nText')
        self.assertLessEqual(len(self.post(self.admin).json()['teaser']), 250)

    def test_prompt_enthaelt_hinweis_und_parameter_gehen_an_den_client(self):
        self.post(self.leiter_a, hinweise='Kuchenbuffet', umfang='kurz', stil='sachlich')
        cfg, messages, max_tokens = self.chat.call_args.args
        self.assertEqual(cfg.modell, 'test/modell')
        self.assertIn('<nutzerhinweise>\nKuchenbuffet\n</nutzerhinweise>', messages[1]['content'])
        self.assertIn('ca. 100 Wörter', messages[0]['content'])
        self.assertEqual(max_tokens, 800 + 1500)  # kurz + Zuschlag (Reasoning nicht gesetzt)

    @ki_settings(KI_REASONING='aus')
    def test_reasoning_aus_ohne_zuschlag(self):
        self.post(self.leiter_a, umfang='kurz')
        self.assertEqual(self.chat.call_args.args[2], 800)
        self.assertEqual(self.chat.call_args.args[0].reasoning, 'minimal')

    def test_bezug_veranstaltung(self):
        r = self.client.post(URL, data={'liga_id': self.liga_a.id, 'veranstaltung_id': self.va_a.id,
                                        'stil': 'sachlich', 'umfang': 'lang'},
                             content_type='application/json', **self.auth(self.co_a))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn('zur Saison 2026', self.chat.call_args.args[1][1]['content'])

    def test_admin_und_co_verantwortlicher_duerfen(self):
        for user in (self.admin, self.co_a):
            self.assertEqual(self.post(user).status_code, 200)

    # ── Zugriff und Scoping ──────────────────────────────────────────────────

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.post().status_code, 401)
        self.chat.assert_not_called()

    def test_andere_rollen_403(self):
        for user in (self.sport, self.ausrichter, self.make_user('plain2_ki')):
            self.assertEqual(self.post(user).status_code, 403)
        self.chat.assert_not_called()

    def test_fremde_liga_403_ohne_llm_aufruf_und_ohne_verbrauch(self):
        r = self.post(self.leiter_a, liga_id=self.liga_b.id, wettkampftag_id=self.tag_b.id)
        self.assertEqual(r.status_code, 403)
        self.chat.assert_not_called()
        self.assertEqual(KiNutzung.objects.count(), 0)

    def test_unbekannte_liga_404(self):
        self.assertEqual(self.post(self.admin, liga_id=99999).status_code, 404)

    def test_bezug_einer_anderen_liga_404(self):
        self.assertEqual(self.post(self.leiter_a, wettkampftag_id=self.tag_b.id).status_code, 404)
        r = self.client.post(URL, data={'liga_id': self.liga_a.id, 'veranstaltung_id': self.va_b.id,
                                        'stil': 'lebendig', 'umfang': 'mittel'},
                             content_type='application/json', **self.auth(self.leiter_a))
        self.assertEqual(r.status_code, 404)
        self.assertEqual(self.post(self.admin, wettkampftag_id=99999).status_code, 404)
        self.chat.assert_not_called()

    def test_veranstaltung_in_phase_geplant_hat_keine_oeffentlichen_daten(self):
        Veranstaltung.objects.filter(pk=self.va_a.pk).update(phase=1)
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 404)
        self.assertIn('öffentlichen Daten', r.json()['detail'])
        self.chat.assert_not_called()

    def test_aktive_rolle_sportleiter_ist_nicht_zustaendig(self):
        user = self.grant(self.make_user('ll_sp2_ki'), 'change_liga', 'manage_own_verein')
        self.liga_a.co_verantwortliche.add(user)
        r = self.client.post(URL, data=self.body(), content_type='application/json',
                             **self.auth(user), **{ROLLE: 'SPORTLEITER'})
        self.assertEqual(r.status_code, 403)

    # ── Validierung ──────────────────────────────────────────────────────────

    def test_validierung_422(self):
        bad_bodies = [
            {'stil': 'frech'}, {'umfang': 'riesig'}, {'hinweise': 'x' * 1001},
            {'wettkampftag_id': None},  # kein Bezug
            {'veranstaltung_id': self.va_a.id},  # beide Bezüge
            {'liga_id': 'abc'},
        ]
        for extra in bad_bodies:
            with self.subTest(extra):
                self.assertEqual(self.post(self.admin, **extra).status_code, 422)
        self.chat.assert_not_called()
        self.assertEqual(KiNutzung.objects.count(), 0)

    # ── Deaktiviert ──────────────────────────────────────────────────────────

    def test_deaktiviert_503_ohne_llm_aufruf(self):
        for key in ('KI_BASE_URL', 'KI_API_KEY', 'KI_MODELL', 'KI_BUDGET_EUR'):
            with self.subTest(key), ki_settings(**{key: ''}):
                r = self.post(self.leiter_a)
                self.assertEqual(r.status_code, 503)
                self.assertNotIn(KEY, r.content.decode())
        self.chat.assert_not_called()

    # ── Limits ───────────────────────────────────────────────────────────────

    def test_budget_aufgebraucht_429_mit_periode_ende_und_ohne_llm_aufruf(self):
        KiNutzung.objects.create(user=self.leiter_a, status='ok', kosten_eur=Decimal('1.00'))
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 429)
        data = r.json()
        self.assertEqual(data['grund'], 'budget')
        self.assertTrue(data['periode_ende'])
        self.chat.assert_not_called()
        # ein anderer User ist nicht betroffen
        self.assertEqual(self.post(self.co_a).status_code, 200)

    def test_budget_des_vormonats_blockiert_nicht(self):
        n = KiNutzung.objects.create(user=self.leiter_a, status='ok', kosten_eur=Decimal('1.00'))
        KiNutzung.objects.filter(pk=n.pk).update(zeitpunkt=timezone.now() - datetime.timedelta(days=45))
        self.assertEqual(self.post(self.leiter_a).status_code, 200)

    @ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='1000')
    def test_token_budget_429(self):
        self.chat.return_value = ok(i=800, o=300)
        self.assertEqual(self.post(self.leiter_a).status_code, 200)  # letzter Aufruf darf überschreiten
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()['grund'], 'budget')

    @ki_settings(KI_COOLDOWN_SECONDS='30')
    def test_cooldown_zwischen_zwei_aufrufen(self):
        self.assertEqual(self.post(self.leiter_a).status_code, 200)
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()['grund'], 'cooldown')
        self.assertGreater(r.json()['retry_after'], 0)
        self.assertEqual(self.chat.call_count, 1)
        self.assertEqual(self.post(self.co_a).status_code, 200)  # pro User

    def test_parallel_laufender_aufruf_wird_abgelehnt(self):
        cache.set(f'ki:lock:{self.leiter_a.pk}', '1', 60)
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()['grund'], 'parallel')
        self.chat.assert_not_called()

    def test_lock_wird_nach_erfolg_und_fehler_freigegeben(self):
        self.assertEqual(self.post(self.leiter_a).status_code, 200)
        self.chat.side_effect = KiFehler(502, 'x')
        self.assertEqual(self.post(self.leiter_a).status_code, 502)
        self.chat.side_effect = None
        self.assertEqual(self.post(self.leiter_a).status_code, 200)

    # ── Anbieter-Fehler ──────────────────────────────────────────────────────

    def test_anbieterfehler_502_504_zaehlen_nicht_zum_budget(self):
        for status in (502, 504):
            with self.subTest(status):
                self.chat.side_effect = KiFehler(status, 'Allgemeine Meldung')
                r = self.post(self.leiter_a)
                self.assertEqual(r.status_code, status)
                self.assertEqual(r.json()['detail'], 'Allgemeine Meldung')
        self.assertEqual(KiNutzung.objects.filter(status='ok').count(), 0)
        data = self.get(STATUS, self.leiter_a).json()
        self.assertEqual(data['budget_verbraucht'], 0.0)

    def test_unverwertbare_antwort_502_aber_tokens_zaehlen(self):
        self.chat.return_value = ok('TEASER: nur ein Teaser')
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 502)
        self.assertEqual(KiNutzung.objects.filter(status='ok').count(), 1)

    def test_api_key_taucht_nie_in_antworten_oder_logs_auf(self):
        with self.assertLogs('kiassistent', level='INFO') as logs:
            with ki_settings(KI_MODELL=''):
                r = self.post(self.leiter_a)
        self.assertNotIn(KEY, r.content.decode())
        self.assertNotIn(KEY, '\n'.join(logs.output))
        r = self.post(self.leiter_a)
        self.assertNotIn(KEY, r.content.decode())
        self.assertNotIn(KEY, str(self.get(STATUS, self.leiter_a).content))
