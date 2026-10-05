"""Settings-Variante nur für die Perf-Messung (Issue #100): identisch zu backend.settings, aber mit
persistenten DB-Verbindungen. Dient dem Nachweis, wie viel der Verbindungsaufbau pro Request kostet.
Produktivcode bleibt unverändert."""
from backend.settings import *  # noqa: F401,F403

DATABASES['default']['CONN_MAX_AGE'] = 60  # noqa: F405
DATABASES['default']['CONN_HEALTH_CHECKS'] = True  # noqa: F405
