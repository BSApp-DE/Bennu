"""ENV-Konfiguration des KI-Entwurfs (Issue #154) an genau einer Stelle.

Die Defaults passen zu OpenRouter (`https://openrouter.ai/api/v1`), jeder OpenAI-kompatible
Anbieter funktioniert über Base-URL, API-Key und Modell. Das Feature ist nur aktiv, wenn alles
Nötige gesetzt und gültig ist — vor allem ein Budget pro User (nie ohne Begrenzung betreiben).
"""
import logging
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from django.conf import settings

logger = logging.getLogger('kiassistent')

PERIODEN = ('tag', 'woche', 'monat')
_LOKALE_HOSTS = ('localhost', '127.0.0.1', '::1')
EINHEIT_EUR = 'eur'
EINHEIT_TOKENS = 'tokens'

# KI_REASONING: deutsche Kurzformen plus Rohwerte des Anbieters (OpenRouter/OpenAI)
REASONING_ALIASE = {
    'aus': 'minimal',
    'niedrig': 'low',
    'mittel': 'medium',
    'hoch': 'high',
}
REASONING_ROHWERTE = {'none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'}
REASONING_FORMATE = ('auto', 'openrouter', 'openai')


@dataclass(frozen=True)
class KiConfig:
    enabled: bool
    fehler: str = ''
    base_url: str = ''
    api_key: str = field(default='', repr=False)  # nie im repr/Log (Issue #164)
    modell: str = ''
    periode: str = 'monat'
    einheit: str = EINHEIT_EUR
    budget: Decimal = Decimal(0)
    preis_input: Decimal = Decimal(0)
    preis_output: Decimal = Decimal(0)
    timeout: float = 60.0
    reasoning: str = ''  # bereits auf den Anbieterwert abgebildet, leer = nichts senden
    reasoning_format: str = 'openai'  # 'openrouter' | 'openai' (aufgelöst)
    max_tokens_param: str = 'max_tokens'
    max_tokens: int | None = None  # Override des berechneten Antwort-Limits, None = berechnen
    referer: str = ''
    titel: str = ''
    cooldown: int = 20


def _dezimal(value) -> Decimal | None:
    text = str(value or '').strip().replace(',', '.')
    if not text:
        return None
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise ValueError(f'Ungültige Zahl: {text!r}')
    if not d.is_finite() or d < 0:
        raise ValueError(f'Ungültige Zahl: {text!r}')
    return d


_TIMEOUT_PUFFER = 5  # Sekunden Abstand zum Gunicorn-Worker-Timeout
_warnung_ausgegeben = False


def _begrenze_timeout(timeout: float, gunicorn_timeout: str) -> float:
    """Der KI-Aufruf läuft synchron im Gunicorn-Worker. Ist `KI_TIMEOUT` nicht kleiner als dessen
    Timeout, schießt Gunicorn den Worker ab, bevor unser Timeout greift (Security-Review M2,
    Issue #159) → auf `GUNICORN_TIMEOUT - 5 s` begrenzen. Ohne die Variable (lokaler Dev-Server)
    bleibt der Wert unverändert."""
    global _warnung_ausgegeben
    try:
        grenze = float(gunicorn_timeout) - _TIMEOUT_PUFFER if gunicorn_timeout else None
    except ValueError:
        return timeout
    if grenze is None:
        return timeout
    grenze = max(grenze, 1.0)
    if timeout > grenze:
        if not _warnung_ausgegeben:
            logger.warning('KI_TIMEOUT=%s s liegt nicht unter dem Gunicorn-Timeout (%s s) und wird auf '
                           '%s s begrenzt.', timeout, gunicorn_timeout, grenze)
            _warnung_ausgegeben = True
        return grenze
    return timeout


def _aus(fehler: str) -> KiConfig:
    return KiConfig(enabled=False, fehler=fehler)


def get_config() -> KiConfig:
    """Liest die Einstellungen bei jedem Aufruf (testbar mit override_settings)."""
    s = settings
    base_url = str(getattr(s, 'KI_BASE_URL', '') or '').strip().rstrip('/')
    api_key = str(getattr(s, 'KI_API_KEY', '') or '').strip()
    modell = str(getattr(s, 'KI_MODELL', '') or '').strip()
    if not base_url:
        return _aus('KI_BASE_URL fehlt')
    if not api_key:
        return _aus('KI_API_KEY fehlt')
    if not modell:
        return _aus('KI_MODELL fehlt')
    parsed_url = urlparse(base_url)
    if parsed_url.scheme not in ('http', 'https') or not parsed_url.netloc:
        return _aus('KI_BASE_URL ist keine gültige http(s)-URL')
    if parsed_url.scheme == 'http' and (parsed_url.hostname or '') not in _LOKALE_HOSTS:
        # Der API-Key ginge sonst im Klartext über das Netz (Security-Review N4, Issue #164)
        return _aus('KI_BASE_URL muss https:// nutzen (http:// nur für localhost)')

    periode = str(getattr(s, 'KI_PERIODE', '') or 'monat').strip().lower()
    if periode not in PERIODEN:
        return _aus('KI_PERIODE ungültig')

    try:
        budget_eur = _dezimal(getattr(s, 'KI_BUDGET_EUR', ''))
        budget_tokens = _dezimal(getattr(s, 'KI_BUDGET_TOKENS', ''))
        preis_in = _dezimal(getattr(s, 'KI_PREIS_INPUT_PRO_MIO', ''))
        preis_out = _dezimal(getattr(s, 'KI_PREIS_OUTPUT_PRO_MIO', ''))
    except ValueError as e:
        return _aus(str(e))

    if budget_eur is not None:  # EUR hat Vorrang vor Tokens
        if budget_eur <= 0:
            return _aus('KI_BUDGET_EUR muss größer 0 sein')
        if preis_in is None or preis_out is None:
            return _aus('KI_BUDGET_EUR braucht KI_PREIS_INPUT_PRO_MIO und KI_PREIS_OUTPUT_PRO_MIO')
        if preis_in <= 0 or preis_out <= 0:
            # Preise 0 ergäben Kosten 0 und damit ein faktisch unbegrenztes Budget
            return _aus('KI_PREIS_*_PRO_MIO müssen größer 0 sein (für kostenlose Modelle KI_BUDGET_TOKENS nutzen)')
        einheit, budget = EINHEIT_EUR, budget_eur
    elif budget_tokens is not None:
        if budget_tokens <= 0:
            return _aus('KI_BUDGET_TOKENS muss größer 0 sein')
        einheit, budget = EINHEIT_TOKENS, budget_tokens
    else:
        return _aus('Kein Budget gesetzt (KI_BUDGET_EUR oder KI_BUDGET_TOKENS)')

    try:
        timeout = float(str(getattr(s, 'KI_TIMEOUT', '') or '60').replace(',', '.'))
        cooldown = int(str(getattr(s, 'KI_COOLDOWN_SECONDS', '') or '20'))
    except ValueError:
        return _aus('KI_TIMEOUT/KI_COOLDOWN_SECONDS ungültig')
    if not 1 <= timeout <= 600 or not 0 <= cooldown <= 3600:
        return _aus('KI_TIMEOUT/KI_COOLDOWN_SECONDS außerhalb des erlaubten Bereichs')
    timeout = _begrenze_timeout(timeout, str(getattr(s, 'GUNICORN_TIMEOUT', '') or '').strip())

    reasoning_raw = str(getattr(s, 'KI_REASONING', '') or '').strip().lower()
    reasoning = ''
    if reasoning_raw:
        reasoning = REASONING_ALIASE.get(reasoning_raw, reasoning_raw)
        if reasoning not in REASONING_ROHWERTE:
            return _aus('KI_REASONING ungültig')

    fmt = str(getattr(s, 'KI_REASONING_FORMAT', '') or 'auto').strip().lower()
    if fmt not in REASONING_FORMATE:
        return _aus('KI_REASONING_FORMAT ungültig')
    if fmt == 'auto':
        fmt = 'openrouter' if 'openrouter.ai' in (urlparse(base_url).hostname or '') else 'openai'

    tokens_param = str(getattr(s, 'KI_MAX_TOKENS_PARAM', '') or 'max_tokens').strip()
    if tokens_param not in ('max_tokens', 'max_completion_tokens'):
        return _aus('KI_MAX_TOKENS_PARAM ungültig')

    max_tokens_raw = str(getattr(s, 'KI_MAX_TOKENS', '') or '').strip()
    max_tokens = None
    if max_tokens_raw:
        try:
            max_tokens = int(max_tokens_raw)
        except ValueError:
            return _aus('KI_MAX_TOKENS ungültig')
        if not 100 <= max_tokens <= 100_000:
            return _aus('KI_MAX_TOKENS außerhalb des erlaubten Bereichs (100–100000)')

    return KiConfig(
        enabled=True,
        base_url=base_url,
        api_key=api_key,
        modell=modell,
        periode=periode,
        einheit=einheit,
        budget=budget,
        preis_input=preis_in or Decimal(0),
        preis_output=preis_out or Decimal(0),
        timeout=timeout,
        reasoning=reasoning,
        reasoning_format=fmt,
        max_tokens_param=tokens_param,
        max_tokens=max_tokens,
        referer=str(getattr(s, 'KI_REFERER', '') or '').strip(),
        titel=str(getattr(s, 'KI_TITEL', '') or '').strip(),
        cooldown=cooldown,
    )
