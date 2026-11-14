"""Security-Review M3 (Issue #160): Reservierung und Verbuchung aller abgerechneten Aufrufe."""
from decimal import Decimal
from unittest import mock

import urllib3
from django.core.cache import cache

from kiassistent import budget
from kiassistent.client import ChatErgebnis, KiFehler, chat_completion
from kiassistent.config import get_config
from kiassistent.models import KiNutzung
from kiassistent.tests.helpers import FakeResponse, completion, ki_settings
from kiassistent.tests.test_api import STATUS, KiApiBase

MESSAGES = [{'role': 'user', 'content': 'x'}]
MAX_MITTEL = 1500 + 1500  # Umfang „mittel“, Reasoning nicht gesetzt


def _client(request_return=None, **kw):
    with mock.patch('kiassistent.client._http.request', return_value=request_return, **kw):
        try:
            return chat_completion(get_config(), MESSAGES, 100)
        except KiFehler as e:
            return e


@ki_settings()
class ClientAbrechnungTests(KiApiBase):

    def test_lese_timeout_ist_unsicher_ohne_tokens(self):
        e = _client(side_effect=urllib3.exceptions.ReadTimeoutError(None, '/', 't'))
        self.assertEqual(e.status, 504)
        self.assertTrue(e.unsicher)
        self.assertIsNone(e.input_tokens)

    def test_verbindungs_fehler_sind_sicher_nicht_abgerechnet(self):
        for fehler in (
            urllib3.exceptions.ConnectTimeoutError(None, 'x'),
            urllib3.exceptions.MaxRetryError(None, '/', 'x'),
            urllib3.exceptions.NewConnectionError(None, 'x'),
        ):
            e = _client(side_effect=fehler)
            self.assertIsInstance(e, KiFehler, fehler)
            self.assertFalse(e.unsicher, type(fehler).__name__)
            self.assertIsNone(e.input_tokens)

    def test_abbruch_mitten_in_der_antwort_ist_unsicher(self):
        e = _client(side_effect=urllib3.exceptions.ProtocolError('abgebrochen'))
        self.assertEqual(e.status, 502)
        self.assertTrue(e.unsicher)

    def test_http_fehler_sind_sicher_nicht_abgerechnet(self):
        for status in (400, 401, 429, 500, 503):
            e = _client(FakeResponse(status, {'error': 'x'}))
            self.assertFalse(e.unsicher, status)
            self.assertIsNone(e.input_tokens)

    def test_200_ohne_json_ist_unsicher(self):
        e = _client(FakeResponse(200, raw=b'kein json'))
        self.assertTrue(e.unsicher)
        self.assertIsNone(e.input_tokens)

    def test_200_mit_usage_aber_unbrauchbarem_text_wird_mit_echtem_verbrauch_abgerechnet(self):
        for text, finish in (('', 'stop'), ('   ', 'content_filter'), (None, 'stop')):
            body = {'choices': [{'message': {'content': text}, 'finish_reason': finish}],
                    'usage': {'prompt_tokens': 9000, 'completion_tokens': 4000}}
            e = _client(FakeResponse(200, body))
            self.assertIsInstance(e, KiFehler, (text, finish))
            self.assertEqual((e.input_tokens, e.output_tokens), (9000, 4000))
            self.assertFalse(e.unsicher)

    def test_200_mit_usage_aber_kaputten_choices_wird_abgerechnet(self):
        for body in ({'choices': [], 'usage': {'prompt_tokens': 7, 'completion_tokens': 3}},
                     {'usage': {'prompt_tokens': 7, 'completion_tokens': 3}}):
            e = _client(FakeResponse(200, body))
            self.assertEqual((e.input_tokens, e.output_tokens), (7, 3))

    def test_200_ohne_usage_und_unbrauchbar_ist_unsicher(self):
        e = _client(FakeResponse(200, completion(text='  ', usage=False)))
        self.assertTrue(e.unsicher)
        self.assertIsNone(e.input_tokens)


@ki_settings()
class ReservierungApiTests(KiApiBase):

    def setUp(self):
        super().setUp()
        cache.clear()

    def _post_mit(self, **chat_kw):
        with mock.patch('kiassistent.api.chat_completion', **chat_kw) as chat:
            return self.post(self.leiter_a), chat

    def test_reservierung_zaehlt_bereits_waehrend_des_aufrufs(self):
        gesehen = {}

        def waehrend(cfg, messages, max_tokens):
            n = KiNutzung.objects.get()
            gesehen['status'], gesehen['out'] = n.status, n.output_tokens
            gesehen['verbraucht'] = budget.budget_stand(self.leiter_a, cfg).verbraucht
            return ChatErgebnis(text='TITEL: T\n\nText.', input_tokens=10, output_tokens=5)

        r, _ = self._post_mit(side_effect=waehrend)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((gesehen['status'], gesehen['out']), ('ok', MAX_MITTEL))
        self.assertGreater(gesehen['verbraucht'], 0)
        n = KiNutzung.objects.get()  # nach dem Erfolg: echter Verbrauch statt Schätzung
        self.assertEqual((n.input_tokens, n.output_tokens), (10, 5))

    def test_worker_abbruch_laesst_die_schaetzung_gebucht_und_gibt_den_lock_frei(self):
        with mock.patch('kiassistent.api.chat_completion', side_effect=SystemExit):
            with self.assertRaises(SystemExit):
                self.post(self.leiter_a)
        n = KiNutzung.objects.get()
        self.assertEqual((n.status, n.output_tokens), ('ok', MAX_MITTEL))
        self.assertGreater(n.kosten_eur, 0)
        self.assertFalse(cache.get(f'ki:lock:{self.leiter_a.pk}'))
        self.assertGreater(self.get(STATUS, self.leiter_a).json()['budget_verbraucht'], 0)

    def test_lese_timeout_laesst_die_schaetzung_gebucht(self):
        r, _ = self._post_mit(side_effect=KiFehler(504, 'Timeout', unsicher=True))
        self.assertEqual(r.status_code, 504)
        n = KiNutzung.objects.get()
        self.assertEqual((n.status, n.output_tokens), ('ok', MAX_MITTEL))
        self.assertGreater(self.get(STATUS, self.leiter_a).json()['budget_verbraucht'], 0)

    def test_sicher_nicht_abgerechnete_fehler_geben_frei(self):
        r, _ = self._post_mit(side_effect=KiFehler(502, 'Verbindung'))
        self.assertEqual(r.status_code, 502)
        n = KiNutzung.objects.get()
        self.assertEqual((n.status, n.input_tokens, n.output_tokens, n.kosten_eur), ('fehler', 0, 0, 0))
        self.assertEqual(self.get(STATUS, self.leiter_a).json()['budget_verbraucht'], 0.0)

    def test_antwort_200_ohne_text_wird_ueber_den_client_mit_echtem_verbrauch_gebucht(self):
        body = {'choices': [{'message': {'content': ''}, 'finish_reason': 'content_filter'}],
                'usage': {'prompt_tokens': 9000, 'completion_tokens': 4000}}
        with mock.patch('kiassistent.client._http.request', return_value=FakeResponse(200, body)):
            r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 502)
        n = KiNutzung.objects.get()
        self.assertEqual((n.status, n.input_tokens, n.output_tokens), ('ok', 9000, 4000))
        # 9000 * 1 + 4000 * 2 pro Mio = 0.017 EUR
        self.assertEqual(n.kosten_eur, Decimal('0.017000'))

    @ki_settings(KI_PREIS_INPUT_PRO_MIO='1000', KI_PREIS_OUTPUT_PRO_MIO='1000')
    def test_wiederholte_timeouts_erschoepfen_das_budget(self):
        r, _ = self._post_mit(side_effect=KiFehler(504, 'Timeout', unsicher=True))
        self.assertEqual(r.status_code, 504)
        with mock.patch('kiassistent.api.chat_completion') as chat:
            r = self.post(self.leiter_a)
            self.assertEqual(r.status_code, 429)
            self.assertEqual(r.json()['grund'], 'budget')
            chat.assert_not_called()

    @ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='100000')
    def test_token_modus_bucht_input_plus_maximale_ausgabe(self):
        r, _ = self._post_mit(side_effect=KiFehler(504, 'Timeout', unsicher=True))
        data = self.get(STATUS, self.leiter_a).json()
        n = KiNutzung.objects.get()
        self.assertEqual(data['budget_verbraucht'], float(n.input_tokens + n.output_tokens))
        self.assertEqual(n.output_tokens, MAX_MITTEL)
        self.assertGreater(n.input_tokens, 0)

    def test_ohne_schaetzung_bleibt_das_alte_verhalten(self):
        n = budget.reserviere(self.leiter_a, None, get_config())
        self.assertEqual(n.status, 'fehler')
        self.assertEqual(budget.budget_stand(self.leiter_a, get_config()).verbraucht, 0)

    def test_schaetzung_der_prompt_tokens(self):
        self.assertEqual(budget.schaetze_input_tokens([{'content': 'a' * 300}, {'content': 'b' * 300}]), 201)
        self.assertEqual(budget.schaetze_input_tokens([]), 1)
