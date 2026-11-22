"""Dünner Telegram-Bot-API-Client (Issue #211).

Bewusst über das ohnehin gepinnte ``urllib3`` (wie ``kiassistent/client.py``). Das Modul ist die
einzige Stelle, die mit Telegram spricht (in Tests per ``mock.patch`` ersetzt). Der Bot-Token
steht nur in der Request-URL und wird weder geloggt noch in Fehlermeldungen weitergegeben:
Fehler werden ohne die verkettete urllib3-Exception (die die URL enthält) neu ausgelöst.
"""
import json
import logging

import urllib3
from django.conf import settings

logger = logging.getLogger('benachrichtigungen')

API_BASE = 'https://api.telegram.org'
ALLOWED_UPDATES = ['message', 'callback_query', 'my_chat_member']

_http = urllib3.PoolManager(retries=False)


class TelegramError(Exception):
    """Fehler bei Telegram. Die Nachricht enthält nie den Token."""


class TelegramRateLimited(TelegramError):
    """HTTP 429: Telegram verlangt eine Pause von ``retry_after`` Sekunden."""

    def __init__(self, retry_after: int):
        super().__init__(f'HTTP 429 (retry_after={retry_after})')
        self.retry_after = retry_after


class TelegramBlocked(TelegramError):
    """Telegram antwortet mit 403: der Nutzer hat den Bot blockiert oder den Chat gelöscht."""


def _call(method: str, payload: dict, timeout: float = 10) -> dict:
    token = getattr(settings, 'TELEGRAM_BOT_TOKEN', '')
    if not token:
        raise TelegramError('Telegram ist nicht konfiguriert.')
    try:
        resp = _http.request(
            'POST', f'{API_BASE}/bot{token}/{method}',
            body=json.dumps(payload).encode(),
            headers={'Content-Type': 'application/json'},
            timeout=urllib3.Timeout(total=timeout, connect=5),
        )
    except urllib3.exceptions.HTTPError as e:
        # `from None`: die urllib3-Exception enthält die URL und damit den Token.
        raise TelegramError(f'{method}: {type(e).__name__}') from None
    if resp.status == 403:
        raise TelegramBlocked(f'{method}: HTTP 403')
    if resp.status == 429:
        raise TelegramRateLimited(_retry_after(resp))
    if resp.status != 200:
        raise TelegramError(f'{method}: HTTP {resp.status}{_description(resp)}')
    try:
        return json.loads(resp.data)
    except ValueError:
        raise TelegramError(f'{method}: ungültige Antwort') from None


def _description(resp) -> str:
    """Telegrams ``description`` (z. B. „Bad Request: bad webhook: …“) — enthält nie den Token."""
    try:
        desc = json.loads(resp.data).get('description')
    except (ValueError, AttributeError):
        return ''
    return f' – {str(desc)[:200]}' if desc else ''


def _retry_after(resp) -> int:
    try:
        return max(1, int(json.loads(resp.data)['parameters']['retry_after']))
    except (ValueError, KeyError, TypeError):
        return 1


def send_message(chat_id: int, text: str, buttons: list[list[tuple[str, str]]] | None = None,
                 url_button: tuple[str, str] | None = None) -> None:
    """``buttons``: Zeilen von ``(Beschriftung, callback_data)``. ``url_button``: eine eigene
    Zeile mit einem Link-Button ``(Beschriftung, https-URL)``."""
    payload: dict = {'chat_id': chat_id, 'text': text, 'disable_web_page_preview': True}
    rows = [[{'text': label, 'callback_data': data} for label, data in row] for row in buttons or []]
    if url_button:
        rows.append([{'text': url_button[0], 'url': url_button[1]}])
    if rows:
        payload['reply_markup'] = {'inline_keyboard': rows}
    _call('sendMessage', payload)


def answer_callback_query(callback_query_id: str, text: str = '') -> None:
    payload = {'callback_query_id': callback_query_id}
    if text:
        payload['text'] = text
    _call('answerCallbackQuery', payload)


def set_webhook(url: str, secret: str) -> None:
    _call('setWebhook', {'url': url, 'secret_token': secret, 'allowed_updates': ALLOWED_UPDATES})


def delete_webhook() -> None:
    _call('deleteWebhook', {})


def get_updates(offset: int | None, poll_seconds: int = 25) -> list[dict]:
    """Long-Polling (nur Entwicklung, ``telegram_poll``). Telegram hält die Anfrage bis zu
    ``poll_seconds`` offen, das HTTP-Timeout liegt bewusst darüber."""
    payload: dict = {'timeout': poll_seconds, 'allowed_updates': ALLOWED_UPDATES}
    if offset is not None:
        payload['offset'] = offset
    result = _call('getUpdates', payload, timeout=poll_seconds + 10).get('result')
    return result if isinstance(result, list) else []
