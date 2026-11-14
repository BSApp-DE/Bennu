"""Abgeschnittene Antworten werden vom Anbieter abgerechnet und zählen mit echtem Verbrauch zum Budget."""
from decimal import Decimal
from unittest import mock

from django.core.cache import cache

from kiassistent.client import KiFehler, chat_completion
from kiassistent.config import get_config
from kiassistent.models import KiNutzung
from kiassistent.tests.helpers import FakeResponse, completion, ki_settings
from kiassistent.tests.test_api import STATUS, KiApiBase


@ki_settings()
class ClientTests(KiApiBase):

    def _abgeschnitten(self, usage=True):
        body = completion(text='', finish='length', prompt=3265, completion_=4000, usage=usage)
        with mock.patch('kiassistent.client._http.request', return_value=FakeResponse(200, body)):
            with self.assertRaises(KiFehler) as ctx:
                chat_completion(get_config(), [{'role': 'user', 'content': 'x'}], 4000)
        return ctx.exception

    def test_fehler_traegt_den_echten_verbrauch(self):
        fehler = self._abgeschnitten()
        self.assertEqual(fehler.status, 502)
        self.assertEqual((fehler.input_tokens, fehler.output_tokens), (3265, 4000))

    def test_ohne_usage_keine_tokens(self):
        fehler = self._abgeschnitten(usage=False)
        self.assertIsNone(fehler.input_tokens)
        self.assertIsNone(fehler.output_tokens)


@ki_settings()
class ApiTests(KiApiBase):

    def setUp(self):
        super().setUp()
        cache.clear()

    def _post_mit_fehler(self, fehler, user=None):
        with mock.patch('kiassistent.api.chat_completion', side_effect=fehler):
            return self.post(user or self.leiter_a)

    def test_abgeschnittene_antwort_zaehlt_mit_echtem_verbrauch_zum_budget(self):
        r = self._post_mit_fehler(KiFehler(502, 'abgeschnitten', input_tokens=3265, output_tokens=4000))
        self.assertEqual(r.status_code, 502)
        n = KiNutzung.objects.get()
        self.assertEqual((n.status, n.input_tokens, n.output_tokens), ('ok', 3265, 4000))
        # 3265 * 1 + 4000 * 2 pro Mio = 0.011265 EUR
        self.assertEqual(n.kosten_eur, Decimal('0.011265'))
        data = self.get(STATUS, self.leiter_a).json()
        self.assertAlmostEqual(data['budget_verbraucht'], 0.0113, places=4)

    def test_wiederholte_abbrueche_erschoepfen_das_budget(self):
        KiNutzung.objects.create(user=self.leiter_a, status='ok', kosten_eur=Decimal('0.99'))
        self.assertEqual(
            self._post_mit_fehler(KiFehler(502, 'x', input_tokens=100000, output_tokens=100000)).status_code, 502,
        )
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()['grund'], 'budget')

    def test_anbieterfehler_ohne_verbrauch_zaehlen_weiterhin_nicht(self):
        for status in (502, 504):
            self.assertEqual(self._post_mit_fehler(KiFehler(status, 'x')).status_code, status)
        self.assertEqual(KiNutzung.objects.filter(status='ok').count(), 0)

    def test_token_modus_zaehlt_input_plus_output(self):
        with ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='5000'):
            self._post_mit_fehler(KiFehler(502, 'x', input_tokens=1000, output_tokens=2000))
            data = self.get(STATUS, self.leiter_a).json()
            self.assertEqual((data['budget_verbraucht'], data['budget_rest']), (3000.0, 2000.0))
