"""Tests für die Datenbank-Einstellungen in backend/settings.py (Issue #101): persistente
DB-Verbindungen (`CONN_MAX_AGE`) nur im PostgreSQL-Zweig, konfigurierbar per `DB_CONN_MAX_AGE`.

settings.py wird beim Import ausgewertet, daher läuft jeder Fall in einem frischen Subprozess mit
kontrollierter Umgebung (und ohne .env-Datei des Entwicklers: `load_dotenv` wird dort neutralisiert).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BACKEND_DIR = Path(__file__).resolve().parents[2]

_CODE = """
import json, dotenv
dotenv.load_dotenv = lambda *args, **kwargs: False  # keine lokale .env einlesen
import backend.settings as s
print(json.dumps(s.DATABASES['default'], default=str))
"""


def _lade_datenbank_settings(**env) -> subprocess.CompletedProcess:
    umgebung = {'PATH': os.environ.get('PATH', ''), 'SECRET_KEY': 'test-secret', 'PYTHONPATH': str(BACKEND_DIR)}
    umgebung.update(env)
    return subprocess.run(
        [sys.executable, '-c', _CODE], cwd=BACKEND_DIR, env=umgebung, capture_output=True, text=True, timeout=60,
    )


def _datenbank(**env) -> dict:
    ergebnis = _lade_datenbank_settings(**env)
    assert ergebnis.returncode == 0, ergebnis.stderr
    return json.loads(ergebnis.stdout.strip().splitlines()[-1])


POSTGRES = {'DB_ENGINE': 'django.db.backends.postgresql', 'DB_PASSWORD': 'pw'}


class DbConnMaxAgeSettingsTests(SimpleTestCase):

    def test_postgres_default_ist_60_sekunden_mit_health_checks(self):
        db = _datenbank(**POSTGRES)
        self.assertEqual(db['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(db['CONN_MAX_AGE'], 60)
        self.assertIs(db['CONN_HEALTH_CHECKS'], True)

    def test_postgres_override_ueber_env(self):
        self.assertEqual(_datenbank(**POSTGRES, DB_CONN_MAX_AGE='120')['CONN_MAX_AGE'], 120)

    def test_postgres_null_stellt_altes_verhalten_wieder_her(self):
        db = _datenbank(**POSTGRES, DB_CONN_MAX_AGE='0')
        self.assertEqual(db['CONN_MAX_AGE'], 0)
        self.assertIs(db['CONN_HEALTH_CHECKS'], True)

    def test_ungueltiger_wert_bricht_beim_start_ab(self):
        # Fail-fast wie bei den übrigen numerischen Env-Variablen in settings.py
        ergebnis = _lade_datenbank_settings(**POSTGRES, DB_CONN_MAX_AGE='abc')
        self.assertNotEqual(ergebnis.returncode, 0)
        self.assertIn('ValueError', ergebnis.stderr)

    def test_sqlite_zweig_bleibt_unveraendert(self):
        # DB_ENGINE leer = SQLite (Dev/Tests); die Variable greift dort nicht
        db = _datenbank(DB_ENGINE='', DB_CONN_MAX_AGE='120')
        self.assertEqual(db['ENGINE'], 'django.db.backends.sqlite3')
        self.assertNotIn('CONN_MAX_AGE', db)
        self.assertNotIn('CONN_HEALTH_CHECKS', db)
