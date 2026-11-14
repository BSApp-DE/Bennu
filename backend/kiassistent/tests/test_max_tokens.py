"""Optionales festes Token-Limit (KI_MAX_TOKENS) und Diagnose-Log bei abgeschnittener Antwort."""
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase

from kiassistent.client import ChatErgebnis, KiFehler, chat_completion
from kiassistent.config import get_config
from kiassistent.tests.helpers import FakeResponse, completion, ki_settings
from kiassistent.tests.test_api import KiApiBase


class ConfigMaxTokens(SimpleTestCase):

    @ki_settings()
    def test_standard_ist_berechnet(self):
        self.assertIsNone(get_config().max_tokens)

    @ki_settings(KI_MAX_TOKENS='4000')
    def test_override_wird_gelesen(self):
        self.assertEqual(get_config().max_tokens, 4000)

    def test_ungueltige_werte_deaktivieren(self):
        for wert in ('abc', '50', '0', '-5', '1000000', '4.5'):
            with self.subTest(wert), ki_settings(KI_MAX_TOKENS=wert):
                self.assertFalse(get_config().enabled, wert)


@ki_settings()
class ApiMaxTokens(KiApiBase):

    def setUp(self):
        super().setUp()
        cache.clear()
        patcher = mock.patch(
            'kiassistent.api.chat_completion',
            return_value=ChatErgebnis(text='TITEL: T\n\nText.', input_tokens=1, output_tokens=1),
        )
        self.chat = patcher.start()
        self.addCleanup(patcher.stop)

    def test_ohne_override_wird_aus_umfang_und_reasoning_berechnet(self):
        self.post(self.leiter_a, umfang='mittel')
        self.assertEqual(self.chat.call_args.args[2], 1500 + 1500)

    def test_override_ersetzt_die_berechnung_fuer_alle_umfaenge(self):
        with ki_settings(KI_MAX_TOKENS='4321'):
            for umfang in ('kurz', 'mittel', 'lang'):
                self.assertEqual(self.post(self.admin, umfang=umfang).status_code, 200)
                self.assertEqual(self.chat.call_args.args[2], 4321)


@ki_settings()
class AbbruchDiagnose(SimpleTestCase):

    def test_log_nennt_token_zahlen_aber_keine_inhalte_oder_key(self):
        body = completion(text='GEHEIMER INHALT der Antwort', finish='length')
        body['usage'] = {
            'prompt_tokens': 2100, 'completion_tokens': 2500,
            'completion_tokens_details': {'reasoning_tokens': 2400},
        }
        with mock.patch('kiassistent.client._http.request', return_value=FakeResponse(200, body)):
            with self.assertLogs('kiassistent', level='WARNING') as logs, self.assertRaises(KiFehler):
                chat_completion(get_config(), [{'role': 'user', 'content': 'x'}], 2500)
        text = '\n'.join(logs.output)
        self.assertIn('completion_tokens=2500', text)
        self.assertIn('reasoning_tokens=2400', text)
        self.assertIn('Limit=2500', text)
        self.assertNotIn('GEHEIMER INHALT', text)
        self.assertNotIn('sk-test-geheim-123', text)

    def test_log_ohne_usage_bleibt_robust(self):
        body = completion(text='abc', finish='length', usage=False)
        with mock.patch('kiassistent.client._http.request', return_value=FakeResponse(200, body)):
            with self.assertLogs('kiassistent', level='WARNING') as logs, self.assertRaises(KiFehler):
                chat_completion(get_config(), [{'role': 'user', 'content': 'x'}], 100)
        self.assertIn('usage=unbekannt', '\n'.join(logs.output))
