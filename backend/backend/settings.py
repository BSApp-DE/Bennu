import os
import sys
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

_secret_key = os.getenv('SECRET_KEY')
if not _secret_key:
    raise RuntimeError('SECRET_KEY environment variable is not set. Aborting.')
SECRET_KEY = _secret_key

DEBUG = os.getenv('DEBUG', 'False') == 'True'
ALLOW_REGISTRATION = os.getenv('ALLOW_REGISTRATION', 'False') == 'True'

# Captcha ohne Dienstleister (Issue #85): Proof-of-Work + Honeypot + Mindestzeit für POST /api/auth/register.
REGISTER_CAPTCHA_ENABLED = os.getenv('REGISTER_CAPTCHA_ENABLED', 'True') == 'True'
REGISTER_CAPTCHA_DIFFICULTY = int(os.getenv('REGISTER_CAPTCHA_DIFFICULTY', '18'))
if not 1 <= REGISTER_CAPTCHA_DIFFICULTY <= 28:
    raise RuntimeError('REGISTER_CAPTCHA_DIFFICULTY muss zwischen 1 und 28 liegen. Aborting.')
REGISTER_CAPTCHA_MIN_SECONDS = int(os.getenv('REGISTER_CAPTCHA_MIN_SECONDS', '3'))
REGISTER_CAPTCHA_TTL_SECONDS = int(os.getenv('REGISTER_CAPTCHA_TTL_SECONDS', '3600'))
IMPRESSUM_URL = os.getenv('IMPRESSUM_URL', '')
DATENSCHUTZ_URL = os.getenv('DATENSCHUTZ_URL', '')
APP_VERSION = os.getenv('APP_VERSION', 'dev')
APP_BUILD_DATE = os.getenv('APP_BUILD_DATE') or None

ALLOWED_HOSTS = [h for h in os.getenv('ALLOWED_HOSTS', '').split(',') if h]

CSRF_TRUSTED_ORIGINS = [o for o in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',') if o]

# Damit Django hinter einem Reverse-Proxy (z. B. Nginx Proxy Manager) HTTPS erkennt
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Anzahl bekannter Reverse-Proxys vor Django — bestimmt, welcher X-Forwarded-For-
# Eintrag (von rechts gezählt) für IP-basiertes Rate-Limiting vertrauenswürdig ist.
# Siehe backend/request_utils.py::get_client_ip (Issue #108).
TRUSTED_PROXY_HOPS = int(os.getenv('TRUSTED_PROXY_HOPS', '1'))

# Rate-Limit für die öffentliche API (/api/public/*), je Client-IP und Zeitfenster (Issue #122).
# Großzügig, weil hinter der API Scoring-App & Co. hängen können; Whitelist (IPs/CIDRs, kommagetrennt)
# nimmt bekannte zentrale Anwendungen vom Limit aus. Limit 0 = deaktiviert.
PUBLIC_RATE_LIMIT = int(os.getenv('PUBLIC_RATE_LIMIT', '600'))
PUBLIC_RATE_LIMIT_WINDOW = int(os.getenv('PUBLIC_RATE_LIMIT_WINDOW_SECONDS', '60'))
PUBLIC_RATE_LIMIT_WHITELIST = [
    e.strip() for e in os.getenv('PUBLIC_RATE_LIMIT_WHITELIST', '').split(',') if e.strip()
]

# HTTPS-Sicherheits-Header — SSL-Redirect per Env-Var (nicht hardcoded, da hinter Reverse-Proxy)
SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'False') == 'True'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'ninja_extra',
    'ninja_jwt',
    'ninja_jwt.token_blacklist',
    'huey.contrib.djhuey',
    'accounts',
    'user_management',
    'vereinsverwaltung',
    'wettkampf',
    'einstellungen',
    'homepage',
    'backup_manager',
    'nachrichten',
    'kiassistent',
    'benachrichtigungen',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'ninja.compatibility.files.fix_request_files_middleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.AdminMFAMiddleware',
    'backend.request_utils.PublicRateLimitMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # 'backend' ist selbst kein Django-App (APP_DIRS greift nicht) — Projekt-weite
        # Templates (aktuell nur E-Mail-Templates, siehe mail_utils.py) brauchen den
        # expliziten Pfad.
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'backend.wsgi.application'

if os.getenv('DB_ENGINE'):
    DATABASES = {
        'default': {
            'ENGINE': os.getenv('DB_ENGINE'),
            'NAME': os.getenv('DB_NAME', 'bsapp'),
            'USER': os.getenv('DB_USER', 'bsapp'),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', 'db'),
            'PORT': os.getenv('DB_PORT', '5432'),
            # Persistente DB-Verbindungen (Issue #101): ohne CONN_MAX_AGE öffnet Django pro Request
            # eine neue Verbindung (SCRAM-Anmeldung, ca. 9-10 ms CPU je Request, siehe
            # docs/performance-analyse.md). Sekunden; 0 = Verbindung nach jedem Request schließen
            # (altes Verhalten). Gunicorn nutzt synchrone Worker, daher nur wenige offene Verbindungen.
            'CONN_MAX_AGE': int(os.getenv('DB_CONN_MAX_AGE', '60')),
            # Prüft vor Wiederverwendung, ob die Verbindung noch lebt (z. B. nach DB-Neustart).
            'CONN_HEALTH_CHECKS': True,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.getenv('SQLITE_PATH') or BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'de-de'
TIME_ZONE = 'Europe/Berlin'
USE_I18N = False
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

FRONTEND_BUILD_DIR = Path(os.getenv('FRONTEND_BUILD_DIR', str(BASE_DIR.parent / 'frontend' / 'build')))
WHITENOISE_ROOT = str(FRONTEND_BUILD_DIR)
WHITENOISE_INDEX_FILE = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Cache — LocMemCache per Default (in-process, resets on restart).
# In Produktion mit mehreren Worker-Prozessen Redis/Memcached empfohlen:
# CACHE_BACKEND = 'django.core.cache.backends.memcache.PyMemcacheCache'
CACHE_BACKEND = os.getenv('CACHE_BACKEND', 'django.core.cache.backends.locmem.LocMemCache')
CACHES = {
    'default': {
        'BACKEND': CACHE_BACKEND,
        'LOCATION': os.getenv('CACHE_LOCATION', 'bsapp-default'),
        # Django-Default MAX_ENTRIES=300 würde beim Culling Sicherheits-State (Login-/MFA-Zähler) löschen (#123)
        'OPTIONS': {'MAX_ENTRIES': int(os.getenv('CACHE_MAX_ENTRIES', '100000'))},
    },
    # Eigener Cache für die Besucherzähler des Public-Rate-Limits (Issue #123): so kann das Culling
    # der vielen Zähler nie Einträge des default-Caches (MFA-Tokens, Brute-Force-Zähler) verdrängen.
    # Bei DatabaseCache legt `createcachetable` (entrypoint.sh) die zweite Tabelle automatisch an.
    'ratelimit': {
        'BACKEND': os.getenv('RATELIMIT_CACHE_BACKEND', CACHE_BACKEND),
        'LOCATION': os.getenv('RATELIMIT_CACHE_LOCATION', 'bsapp_ratelimit'),
        'OPTIONS': {'MAX_ENTRIES': int(os.getenv('RATELIMIT_CACHE_MAX_ENTRIES', '100000'))},
    },
    # Eigener Cache für öffentliche Berechnungen (Satzchance, Team-Prognose; Security-Review-Härtung):
    # viele öffentlich auslösbare Einträge dürfen per Culling nie MFA-Tokens oder Brute-Force-Zähler
    # des default-Caches verdrängen. Bei DatabaseCache legt `createcachetable` die Tabelle an.
    'public': {
        'BACKEND': os.getenv('PUBLIC_CACHE_BACKEND', CACHE_BACKEND),
        'LOCATION': os.getenv('PUBLIC_CACHE_LOCATION', 'bsapp_public'),
        'OPTIONS': {'MAX_ENTRIES': int(os.getenv('PUBLIC_CACHE_MAX_ENTRIES', '100000'))},
    },
}
if 'test' in sys.argv:
    # Tests leeren den default-Cache (`cache.clear()`): gleicher Speicher, damit das auch den
    # public-Alias leert.
    CACHES['public'] = dict(CACHES['default'])

# CORS
CORS_ALLOWED_ORIGINS = [
    o for o in os.getenv('CORS_ALLOWED_ORIGINS', 'http://localhost:5173').split(',') if o
]
# Nötig damit HttpOnly-Cookies (Refresh-Token) cross-origin gesetzt/gesendet werden (Dev)
CORS_ALLOW_CREDENTIALS = True

# E-Mail — Standard: Konsolen-Backend (gibt Mails im Terminal aus).
# In Produktion EMAIL_BACKEND auf smtp.EmailBackend + SMTP-Zugangsdaten setzen.
EMAIL_BACKEND = os.getenv(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend',
)
EMAIL_HOST = os.getenv('EMAIL_HOST', 'localhost')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '25'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'False') == 'True'
EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False') == 'True'
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@bsapp.de')
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173')

# Benachrichtigungen / Telegram (Issue #209). Ohne TELEGRAM_BOT_TOKEN ist der Kanal deaktiviert.
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_WEBHOOK_SECRET = os.getenv('TELEGRAM_WEBHOOK_SECRET', '')
TELEGRAM_BOT_USERNAME = os.getenv('TELEGRAM_BOT_USERNAME', '')

# KI-Entwurf für Liga-Berichte (Issue #154). Defaults passen zu OpenRouter; jeder
# OpenAI-kompatible Anbieter funktioniert über KI_BASE_URL/KI_API_KEY/KI_MODELL. Ohne API-Key,
# Modell und Budget ist das Feature abgeschaltet (siehe kiassistent/config.py).
KI_BASE_URL = os.getenv('KI_BASE_URL', 'https://openrouter.ai/api/v1')
KI_API_KEY = os.getenv('KI_API_KEY', '')
KI_MODELL = os.getenv('KI_MODELL', '')
KI_PERIODE = os.getenv('KI_PERIODE', 'monat')
KI_BUDGET_EUR = os.getenv('KI_BUDGET_EUR', '')
KI_BUDGET_TOKENS = os.getenv('KI_BUDGET_TOKENS', '')
KI_PREIS_INPUT_PRO_MIO = os.getenv('KI_PREIS_INPUT_PRO_MIO', '')
KI_PREIS_OUTPUT_PRO_MIO = os.getenv('KI_PREIS_OUTPUT_PRO_MIO', '')
KI_TIMEOUT = os.getenv('KI_TIMEOUT', '25')
# Vom Container-Entrypoint gesetzt (Gunicorn-Worker-Timeout); begrenzt KI_TIMEOUT (Issue #159)
GUNICORN_TIMEOUT = os.getenv('GUNICORN_TIMEOUT', '')
KI_REASONING = os.getenv('KI_REASONING', '')
KI_REASONING_FORMAT = os.getenv('KI_REASONING_FORMAT', 'auto')
KI_MAX_TOKENS_PARAM = os.getenv('KI_MAX_TOKENS_PARAM', 'max_tokens')
# Optional: festes Antwort-Token-Limit (inkl. Reasoning) statt der Berechnung aus Umfang + Reasoning
KI_MAX_TOKENS = os.getenv('KI_MAX_TOKENS', '')
KI_REFERER = os.getenv('KI_REFERER') or FRONTEND_URL
KI_TITEL = os.getenv('KI_TITEL', 'BSApp - Bennu')
KI_COOLDOWN_SECONDS = os.getenv('KI_COOLDOWN_SECONDS', '20')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}

# JWT
NINJA_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'UPDATE_LAST_LOGIN': True,
}

# Huey (Task-Queue für geplante/asynchrone Jobs, z.B. automatische Backups).
# RedisHuey verbindet lazy — ein nicht erreichbarer Redis bricht 'manage.py check'
# o.ä. nicht ab, erst ein tatsächlicher Task-Enqueue braucht die Verbindung. Ohne
# explizites 'immediate' fällt djhuey auf settings.DEBUG zurück (siehe
# huey/contrib/djhuey/__init__.py) — das deckt den Dev-Fall ab (DEBUG=True, kein
# lokaler Redis nötig), aber nicht CI: dort läuft die Testsuite bewusst mit
# DEBUG=False (prod-nah), wodurch Huey einen echten Redis erwarten würde, den es
# in der Test-Pipeline nicht gibt (ConnectionRefusedError beim Enqueue, z.B.
# 'manage.py test' → send_mail_rate_limited). Daher zusätzlich zu DEBUG auch
# 'manage.py test' explizit auf immediate=True setzen, statt DEBUG zu ersetzen.
HUEY = {
    'huey_class': 'huey.RedisHuey',
    'name': 'liga',
    'connection': {'url': os.getenv('REDIS_URL', 'redis://localhost:6379/0')},
    'consumer': {'workers': 1, 'worker_type': 'thread'},
    'immediate': DEBUG or 'test' in sys.argv,
}

# Backup/Restore (siehe backup_manager-App). STORAGE_BACKEND="s3" braucht
# zusätzlich 'pip install boto3' sowie die BACKUP_S3_*-Variablen.
BACKUP_MANAGER = {
    'STORAGE_BACKEND': os.getenv('BACKUP_STORAGE_BACKEND', 'local'),
    'LOCAL_DIR': os.getenv('BACKUP_DIR', str(BASE_DIR / 'backups')),
    'DB_DUMP_METHOD': os.getenv('BACKUP_DB_DUMP_METHOD', 'dumpdata'),
    'INCLUDE_MEDIA': os.getenv('BACKUP_INCLUDE_MEDIA', 'True') == 'True',
    'RETENTION_COUNT': int(os.getenv('BACKUP_RETENTION_COUNT', '14')),
    'RETENTION_DAYS': int(os.getenv('BACKUP_RETENTION_DAYS')) if os.getenv('BACKUP_RETENTION_DAYS') else None,
    'MAX_RESTORE_UNCOMPRESSED_MB': int(os.getenv('BACKUP_MAX_RESTORE_UNCOMPRESSED_MB', '10240')),
    'MAX_RESTORE_UPLOAD_MB': int(os.getenv('BACKUP_MAX_RESTORE_UPLOAD_MB', '2048')),
    'S3_BUCKET': os.getenv('BACKUP_S3_BUCKET') or None,
    'S3_PREFIX': os.getenv('BACKUP_S3_PREFIX', 'backups/'),
    'S3_ACCESS_KEY': os.getenv('BACKUP_S3_ACCESS_KEY') or None,
    'S3_SECRET_KEY': os.getenv('BACKUP_S3_SECRET_KEY') or None,
    'S3_ENDPOINT_URL': os.getenv('BACKUP_S3_ENDPOINT_URL') or None,
    'S3_REGION': os.getenv('BACKUP_S3_REGION') or None,
}
