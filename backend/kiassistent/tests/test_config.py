from decimal import Decimal

from django.test import SimpleTestCase

from kiassistent.config import get_config
from kiassistent.tests.helpers import ki_settings


class ConfigTests(SimpleTestCase):

    @ki_settings()
    def test_gueltige_eur_konfiguration(self):
        cfg = get_config()
        self.assertTrue(cfg.enabled)
        self.assertEqual(cfg.einheit, 'eur')
        self.assertEqual(cfg.budget, Decimal('1.00'))
        self.assertEqual(cfg.reasoning_format, 'openrouter')  # auto + openrouter.ai
        self.assertEqual(cfg.reasoning, '')

    @ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='5000')
    def test_token_budget(self):
        cfg = get_config()
        self.assertTrue(cfg.enabled)
        self.assertEqual((cfg.einheit, cfg.budget), ('tokens', Decimal(5000)))

    @ki_settings(KI_BUDGET_TOKENS='5000')
    def test_eur_hat_vorrang_vor_tokens(self):
        self.assertEqual(get_config().einheit, 'eur')

    @ki_settings(KI_BUDGET_EUR='1,50')
    def test_komma_als_dezimaltrenner(self):
        self.assertEqual(get_config().budget, Decimal('1.50'))

    def test_fehlende_pflichtwerte_schalten_ab(self):
        for key in ('KI_BASE_URL', 'KI_API_KEY', 'KI_MODELL'):
            with self.subTest(key), ki_settings(**{key: ''}):
                cfg = get_config()
                self.assertFalse(cfg.enabled)
                self.assertIn(key, cfg.fehler)

    @ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='')
    def test_ohne_budget_deaktiviert(self):
        self.assertFalse(get_config().enabled)

    def test_eur_ohne_preise_deaktiviert(self):
        for key in ('KI_PREIS_INPUT_PRO_MIO', 'KI_PREIS_OUTPUT_PRO_MIO'):
            with self.subTest(key), ki_settings(**{key: ''}):
                self.assertFalse(get_config().enabled)

    def test_ungueltige_werte_deaktivieren(self):
        for key, value in (
            ('KI_BUDGET_EUR', 'abc'), ('KI_BUDGET_EUR', '0'), ('KI_BUDGET_EUR', '-1'),
            ('KI_PERIODE', 'jahr'), ('KI_REASONING', 'sehr-viel'), ('KI_REASONING_FORMAT', 'x'),
            ('KI_MAX_TOKENS_PARAM', 'tokens'), ('KI_TIMEOUT', '0'), ('KI_TIMEOUT', 'abc'),
            ('KI_BASE_URL', 'ftp://x.de'), ('KI_BASE_URL', 'kein-url'),
            ('KI_PREIS_INPUT_PRO_MIO', 'NaN'),
        ):
            with self.subTest(key=key, value=value), ki_settings(**{key: value}):
                self.assertFalse(get_config().enabled, f'{key}={value}')

    def test_reasoning_aliase_und_rohwerte(self):
        for roh, erwartet in (('aus', 'minimal'), ('niedrig', 'low'), ('Mittel', 'medium'),
                              ('hoch', 'high'), ('none', 'none'), ('', '')):
            with self.subTest(roh), ki_settings(KI_REASONING=roh):
                cfg = get_config()
                self.assertTrue(cfg.enabled)
                self.assertEqual(cfg.reasoning, erwartet)

    def test_reasoning_format_auto_erkennt_anbieter(self):
        with ki_settings(KI_BASE_URL='https://api.openai.com/v1'):
            self.assertEqual(get_config().reasoning_format, 'openai')
        with ki_settings(KI_BASE_URL='https://openrouter.ai/api/v1/'):
            cfg = get_config()
            self.assertEqual(cfg.reasoning_format, 'openrouter')
            self.assertEqual(cfg.base_url, 'https://openrouter.ai/api/v1')  # ohne Schrägstrich
        with ki_settings(KI_REASONING_FORMAT='openai'):
            self.assertEqual(get_config().reasoning_format, 'openai')
