"""Security-Review M2 (Issue #159): KI_TIMEOUT liegt unter dem Gunicorn-Timeout, harte Gesamtfrist."""
import time
from unittest import mock

import urllib3
from django.test import SimpleTestCase

from kiassistent import config as ki_config
from kiassistent.client import KiFehler, chat_completion
from kiassistent.config import get_config
from kiassistent.tests.helpers import FakeResponse, completion, ki_settings

MESSAGES = [{'role': 'user', 'content': 'x'}]


class ConfigTimeoutTests(SimpleTestCase):

    def setUp(self):
        ki_config._warnung_ausgegeben = False

    @ki_settings(KI_TIMEOUT='60', GUNICORN_TIMEOUT='30')
    def test_timeout_wird_unter_den_gunicorn_timeout_begrenzt(self):
        with self.assertLogs('kiassistent', level='WARNING') as logs:
            cfg = get_config()
        self.assertTrue(cfg.enabled)
        self.assertEqual(cfg.timeout, 25.0)
        self.assertIn('begrenzt', '\n'.join(logs.output))

    @ki_settings(KI_TIMEOUT='20', GUNICORN_TIMEOUT='30')
    def test_kleinerer_timeout_bleibt_unveraendert(self):
        self.assertEqual(get_config().timeout, 20.0)

    @ki_settings(KI_TIMEOUT='25', GUNICORN_TIMEOUT='30')
    def test_genau_an_der_grenze_bleibt_erhalten(self):
        self.assertEqual(get_config().timeout, 25.0)

    @ki_settings(KI_TIMEOUT='120', GUNICORN_TIMEOUT='')
    def test_ohne_gunicorn_variable_unveraendert(self):
        self.assertEqual(get_config().timeout, 120.0)

    @ki_settings(KI_TIMEOUT='60', GUNICORN_TIMEOUT='120')
    def test_hoeherer_gunicorn_timeout_erlaubt_laengere_aufrufe(self):
        self.assertEqual(get_config().timeout, 60.0)

    @ki_settings(KI_TIMEOUT='60', GUNICORN_TIMEOUT='4')
    def test_sehr_kleiner_gunicorn_timeout_ergibt_mindestens_eine_sekunde(self):
        self.assertEqual(get_config().timeout, 1.0)

    @ki_settings(KI_TIMEOUT='60', GUNICORN_TIMEOUT='abc')
    def test_unlesbare_gunicorn_variable_wird_ignoriert(self):
        self.assertEqual(get_config().timeout, 60.0)

    @ki_settings(KI_TIMEOUT='60', GUNICORN_TIMEOUT='30')
    def test_warnung_nur_einmal(self):
        with self.assertLogs('kiassistent', level='WARNING'):
            get_config()
        with self.assertNoLogs('kiassistent', level='WARNING'):
            get_config()


@ki_settings(KI_TIMEOUT='1')
class GesamtfristTests(SimpleTestCase):

    def test_request_bekommt_total_timeout(self):
        with mock.patch('kiassistent.client._http.request',
                        return_value=FakeResponse(200, completion())) as req:
            chat_completion(get_config(), MESSAGES, 100)
        timeout = req.call_args.kwargs['timeout']
        self.assertEqual(timeout.total, 1.0)

    def test_langsam_troepfelnde_antwort_wird_nach_der_gesamtfrist_abgebrochen(self):
        def haengt(*args, **kwargs):
            while True:  # blockiert, ohne dass ein urllib3-Timeout greift
                pass

        with mock.patch('kiassistent.client._http.request', side_effect=haengt):
            start = time.monotonic()
            with self.assertRaises(KiFehler) as ctx:
                chat_completion(get_config(), MESSAGES, 100)
        self.assertLess(time.monotonic() - start, 4.0)
        self.assertEqual(ctx.exception.status, 504)
        self.assertTrue(ctx.exception.unsicher)  # Anfrage wurde evtl. schon abgerechnet

    def test_normale_antwort_stoppt_den_timer(self):
        import signal
        with mock.patch('kiassistent.client._http.request', return_value=FakeResponse(200, completion())):
            chat_completion(get_config(), MESSAGES, 100)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL)[0], 0)

    def test_urllib3_timeouts_bleiben_erhalten(self):
        with mock.patch('kiassistent.client._http.request',
                        side_effect=urllib3.exceptions.ReadTimeoutError(None, '/', 't')):
            with self.assertRaises(KiFehler) as ctx:
                chat_completion(get_config(), MESSAGES, 100)
        self.assertEqual(ctx.exception.status, 504)
