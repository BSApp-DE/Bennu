import json
from unittest import mock

import urllib3
from django.test import SimpleTestCase

from kiassistent.client import KiFehler, baue_payload, chat_completion
from kiassistent.config import get_config
from kiassistent.tests.helpers import FakeResponse, completion, ki_settings

MESSAGES = [{'role': 'system', 'content': 'sys'}, {'role': 'user', 'content': 'usr'}]


def _call(response=None, **side):
    with mock.patch('kiassistent.client._http.request', return_value=response, **side) as req:
        try:
            ergebnis = chat_completion(get_config(), MESSAGES, 700)
        except KiFehler as e:
            return e, req
    return ergebnis, req


class PayloadTests(SimpleTestCase):

    @ki_settings()
    def test_standard_payload_ohne_reasoning(self):
        payload = baue_payload(get_config(), MESSAGES, 700)
        self.assertEqual(payload, {'model': 'test/modell', 'messages': MESSAGES, 'max_tokens': 700})
        self.assertNotIn('reasoning', payload)
        self.assertNotIn('reasoning_effort', payload)

    @ki_settings(KI_REASONING='niedrig')
    def test_openrouter_sendet_reasoning_objekt(self):
        payload = baue_payload(get_config(), MESSAGES, 700)
        self.assertEqual(payload['reasoning'], {'effort': 'low'})
        self.assertNotIn('reasoning_effort', payload)

    @ki_settings(KI_REASONING='aus', KI_BASE_URL='https://api.example.org/v1')
    def test_openai_format_sendet_reasoning_effort(self):
        payload = baue_payload(get_config(), MESSAGES, 700)
        self.assertEqual(payload['reasoning_effort'], 'minimal')
        self.assertNotIn('reasoning', payload)

    @ki_settings(KI_MAX_TOKENS_PARAM='max_completion_tokens')
    def test_token_parameter_ist_konfigurierbar(self):
        payload = baue_payload(get_config(), MESSAGES, 700)
        self.assertEqual(payload['max_completion_tokens'], 700)
        self.assertNotIn('max_tokens', payload)


class ChatTests(SimpleTestCase):

    @ki_settings()
    def test_erfolg_url_header_und_usage(self):
        ergebnis, req = _call(FakeResponse(200, completion(prompt=1234, completion_=56)))
        self.assertEqual((ergebnis.input_tokens, ergebnis.output_tokens), (1234, 56))
        args, kwargs = req.call_args
        self.assertEqual(args, ('POST', 'https://openrouter.ai/api/v1/chat/completions'))
        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer sk-test-geheim-123')
        self.assertEqual(kwargs['headers']['HTTP-Referer'], 'https://liga.example.org')
        self.assertEqual(kwargs['headers']['X-Title'], 'BSApp - Bennu')
        self.assertFalse(kwargs['redirect'])
        body = json.loads(kwargs['body'])
        self.assertEqual(body['model'], 'test/modell')
        # Der Key steckt nie im Body
        self.assertNotIn('sk-test-geheim-123', kwargs['body'].decode())

    @ki_settings(KI_REFERER='', KI_TITEL='')
    def test_optionale_header_entfallen_wenn_leer(self):
        _, req = _call(FakeResponse(200, completion()))
        headers = req.call_args.kwargs['headers']
        self.assertNotIn('HTTP-Referer', headers)
        self.assertNotIn('X-Title', headers)

    @ki_settings()
    def test_timeout_wird_zu_504(self):
        fehler, _ = _call(side_effect=urllib3.exceptions.ReadTimeoutError(None, '/', 'timeout'))
        self.assertIsInstance(fehler, KiFehler)
        self.assertEqual(fehler.status, 504)

    @ki_settings()
    def test_verbindungsfehler_wird_zu_502_ohne_interna(self):
        fehler, _ = _call(side_effect=urllib3.exceptions.MaxRetryError(None, '/', 'geheimer host'))
        self.assertEqual(fehler.status, 502)
        self.assertNotIn('geheimer host', fehler.detail)
        self.assertNotIn('sk-test-geheim-123', fehler.detail)

    @ki_settings()
    def test_anbieter_http_fehler_wird_zu_502_ohne_body(self):
        for status in (400, 401, 429, 500):
            fehler, _ = _call(FakeResponse(status, {'error': 'sk-test-geheim-123 interna'}))
            self.assertEqual(fehler.status, 502, status)
            self.assertNotIn('interna', fehler.detail)

    @ki_settings()
    def test_kaputte_oder_leere_antworten(self):
        for resp in (FakeResponse(200, raw=b'kein json'), FakeResponse(200, {}),
                     FakeResponse(200, {'choices': []}),
                     FakeResponse(200, completion(text='   ')),
                     FakeResponse(200, {'choices': [{'message': {'content': None}}]})):
            fehler, _ = _call(resp)
            self.assertIsInstance(fehler, KiFehler)
            self.assertEqual(fehler.status, 502)

    @ki_settings()
    def test_abgeschnittene_antwort_ist_fehler(self):
        fehler, _ = _call(FakeResponse(200, completion(finish='length')))
        self.assertIsInstance(fehler, KiFehler)
        self.assertEqual(fehler.status, 502)
        self.assertIn('abgeschnitten', fehler.detail)

    @ki_settings()
    def test_ohne_usage_wird_geschaetzt_statt_gratis(self):
        ergebnis, _ = _call(FakeResponse(200, completion(usage=False)))
        self.assertGreater(ergebnis.input_tokens, 0)
        self.assertGreater(ergebnis.output_tokens, 0)
