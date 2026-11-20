"""Telegram-Bot-Logik (Issue #211): Abos per Deep-Link, Bestätigung, Verwaltung.

Datenschutz: Es wird nur die ``chat_id`` gespeichert (``TelegramAccount``); Name, Username und
Telefonnummer aus den Updates werden weder modelliert noch gelesen. Ein Abo entsteht erst nach
der ausdrücklichen Bestätigung per Button. Bot-Texte sind deutsch mit Du-Ansprache.
"""
import logging
import re

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from wettkampf.models import Liga
from vereinsverwaltung.models import Verein

from .channels import telegram
from .link_tokens import LINK_TOKEN_PATTERN, hash_link_token
from .models import EventType, PublicSubscription, TelegramAccount, TelegramLinkToken
from .schemas import TelegramCallbackQuery, TelegramMessage, TelegramUpdate

logger = logging.getLogger('benachrichtigungen')

# Standard für neue Abos: nur Wettkampftag-Ergebnis und Erinnerung. Hinweise zu jeder einzelnen
# Begegnung (MATCH_FINAL) sind viel Rauschen und werden je Abo per /abos zugeschaltet.
PUBLIC_EVENT_TYPES = [EventType.MATCHDAY_RESULT, EventType.MATCHDAY_REMINDER]

RATE_LIMIT = 30  # Updates je chat_id und Fenster
RATE_WINDOW = 60  # Sekunden

_TARGET_RE = re.compile(r'^(liga|verein)_(\d{1,9})$')
_CALLBACK_SUB_RE = re.compile(r'^sub:(liga|verein):(\d{1,9})$')
_CALLBACK_UNSUB_RE = re.compile(r'^unsub:(\d{1,9})$')
_CALLBACK_TOGGLE_RE = re.compile(r'^tgl:(\d{1,9})$')

HELP_TEXT = (
    'Ich schicke Dir Hinweise zu Ligen und Vereinen, die Du abonniert hast.\n\n'
    'Abonnieren geht über den Link „Telegram“ auf der Liga- oder Vereinsseite der App.\n\n'
    '/abos – Deine Abos anzeigen, einstellen und entfernen\n'
    '/stop – ein Abo beenden\n'
    '/stop_alle – alle Abos beenden\n'
    '/datenschutz – was ich über Dich speichere\n'
    '/hilfe – diese Übersicht'
)
PRIVACY_TEXT = (
    'Ich speichere nur die technische Chat-Kennung Deines Telegram-Chats und die Ligen/Vereine, '
    'die Du abonniert hast. Weder Dein Name noch Deine Telefonnummer oder E-Mail-Adresse werden '
    'gespeichert. Mit /stop_alle löschst Du alle Abos; die Chat-Kennung bleibt nur, solange '
    'Du mit dem Bot schreibst.'
)


# ── Hilfsfunktionen ──────────────────────────────────────────────────────────

def _rate_limited(chat_id: int) -> bool:
    key = f'tg_rate:{chat_id}'
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=RATE_WINDOW)
        count = 1
    return count > RATE_LIMIT


def _send(account: TelegramAccount, text: str, buttons=None) -> None:
    """Sendet eine Nachricht; blockierte Chats werden markiert, Fehler nie mit Token geloggt."""
    try:
        telegram.send_message(account.chat_id, text, buttons)
    except telegram.TelegramBlocked:
        mark_blocked(account)
    except telegram.TelegramError as e:
        logger.warning('Telegram-Versand fehlgeschlagen: %s', e)


def _answer(callback_id: str, text: str = '') -> None:
    try:
        telegram.answer_callback_query(callback_id, text)
    except telegram.TelegramError as e:
        logger.warning('Telegram-Callback-Antwort fehlgeschlagen: %s', e)


def mark_blocked(account: TelegramAccount) -> None:
    if account.blocked_at is None:
        account.blocked_at = timezone.now()
        account.save(update_fields=['blocked_at'])


def _target_name(kind: str, pk: int) -> str | None:
    model = Liga if kind == 'liga' else Verein
    return model.objects.filter(pk=pk).values_list('name', flat=True).first()


def _subscription_label(sub: PublicSubscription) -> str:
    if sub.league_id:
        return f'Liga {sub.league.name}'
    return f'Verein {sub.club.name}'


def _own_subscriptions(account: TelegramAccount):
    return list(account.subscriptions.select_related('league', 'club').order_by('id'))


# ── Befehle ──────────────────────────────────────────────────────────────────

def _cmd_start(account: TelegramAccount, arg: str) -> None:
    if account.blocked_at is not None:  # erneutes /start reaktiviert den Chat
        account.blocked_at = None
        account.save(update_fields=['blocked_at'])
    if not arg:
        _send(account, 'Hallo! Willkommen beim Liga-BSApp-Bot.\n\n' + HELP_TEXT)
        return
    if arg.startswith('link_'):
        _link_account(account, arg[len('link_'):])
        return
    match = _TARGET_RE.match(arg)
    name = _target_name(match.group(1), int(match.group(2))) if match else None
    if not match or name is None:
        _send(account, 'Diesen Link kenne ich leider nicht. Öffne das Abo bitte erneut über die '
                       'Liga- oder Vereinsseite der App.')
        return
    kind, pk = match.group(1), int(match.group(2))
    label = f'die Liga „{name}“' if kind == 'liga' else f'den Verein „{name}“'
    _send(
        account,
        f'Möchtest Du Hinweise zu {label} abonnieren? Du bekommst Ergebnisse und Erinnerungen '
        'zu Wettkampftagen. Dafür speichere ich nur Deine Chat-Kennung.',
        [[('Bestätigen', f'sub:{kind}:{pk}'), ('Abbrechen', 'cancel')]],
    )


def _link_account(account: TelegramAccount, token: str) -> None:
    """``/start link_<token>`` (Issue #213): bindet den Chat an das Konto, das den Token erzeugt hat."""
    invalid = ('Dieser Verknüpfungslink ist abgelaufen oder ungültig. '
               'Erzeuge in der App bitte einen neuen.')
    if not LINK_TOKEN_PATTERN.match(token):
        _send(account, invalid)
        return
    with transaction.atomic():
        link = (TelegramLinkToken.objects.select_for_update()
                .filter(token_hash=hash_link_token(token), used_at__isnull=True,
                        expires_at__gt=timezone.now()).first())
        if link is None:
            _send(account, invalid)
            return
        if account.user_id not in (None, link.user_id):
            _send(account, 'Dieser Telegram-Chat ist bereits mit einem anderen Konto verknüpft. '
                           'Trenne ihn dort zuerst in den Benachrichtigungseinstellungen.')
            return
        account.user_id = link.user_id
        account.save(update_fields=['user'])
        link.used_at = timezone.now()  # einmalig
        link.save(update_fields=['used_at'])
    _send(account, 'Fertig! Dein Telegram ist jetzt mit Deinem BSApp-Konto verknüpft. '
                   'Wähle in den Benachrichtigungseinstellungen der App, ob Du Hinweise auf neue '
                   'Nachrichten hier erhalten möchtest. Den Inhalt Deiner Nachrichten sende ich nie.')


def _cmd_list(account: TelegramAccount, header: str) -> None:
    subs = _own_subscriptions(account)
    if not subs:
        _send(account, 'Du hast aktuell keine Abos.')
        return
    buttons = []
    for s in subs:
        buttons.append([(f'Entfernen: {_subscription_label(s)}', f'unsub:{s.pk}')])
        label = 'Einzelne Begegnungen: an' if EventType.MATCH_FINAL in s.event_types \
            else 'Einzelne Begegnungen: aus'
        buttons.append([(f'{label} ({_subscription_label(s)})', f'tgl:{s.pk}')])
    if len(subs) > 1:
        buttons.append([('Alle entfernen', 'unsub_all')])
    lines = '\n'.join(
        f'• {_subscription_label(s)}'
        + (' (inkl. einzelner Begegnungen)' if EventType.MATCH_FINAL in s.event_types else '')
        for s in subs
    )
    _send(account, header + '\n' + lines, buttons)


def _cmd_stop_all(account: TelegramAccount) -> None:
    deleted, _ = account.subscriptions.all().delete()
    _send(account, f'{deleted} Abo(s) beendet.' if deleted else 'Du hast aktuell keine Abos.')


def _handle_command(account: TelegramAccount, text: str) -> None:
    command, _, arg = text.strip().partition(' ')
    command = command.split('@')[0].lower()
    arg = arg.strip()
    if command == '/start':
        _cmd_start(account, arg)
    elif command == '/abos':
        _cmd_list(account, 'Deine Abos:')
    elif command == '/stop':
        _cmd_list(account, 'Welches Abo möchtest Du beenden?')
    elif command == '/stop_alle':
        _cmd_stop_all(account)
    elif command == '/datenschutz':
        _send(account, PRIVACY_TEXT)
    else:  # /hilfe und alles Unbekannte
        _send(account, HELP_TEXT)


def _handle_callback(account: TelegramAccount, query: TelegramCallbackQuery) -> None:
    data = query.data or ''
    if data == 'cancel':
        _answer(query.id)
        _send(account, 'Okay, abgebrochen.')
    elif m := _CALLBACK_SUB_RE.match(data):
        kind, pk = m.group(1), int(m.group(2))
        if _target_name(kind, pk) is None:
            _answer(query.id, 'Nicht gefunden.')
            return
        target = {'league_id': pk} if kind == 'liga' else {'club_id': pk}
        sub, created = PublicSubscription.objects.get_or_create(
            account=account, **target,
            defaults={'event_types': PUBLIC_EVENT_TYPES, 'confirmed_at': timezone.now()},
        )
        if sub.confirmed_at is None:
            sub.confirmed_at = timezone.now()
            sub.save(update_fields=['confirmed_at'])
        _answer(query.id)
        _send(account, 'Abo eingerichtet: Du bekommst das Ergebnis des Wettkampftags und eine '
                       'Erinnerung am Vortag. Hinweise zu einzelnen Begegnungen kannst Du mit /abos '
                       'zuschalten.' if created else 'Das hast Du schon abonniert.')
    elif m := _CALLBACK_UNSUB_RE.match(data):
        # IDOR-Schutz: nur Abos des eigenen Chats
        deleted, _ = PublicSubscription.objects.filter(pk=int(m.group(1)), account=account).delete()
        _answer(query.id)
        _send(account, 'Abo beendet.' if deleted else 'Dieses Abo gibt es nicht (mehr).')
    elif m := _CALLBACK_TOGGLE_RE.match(data):
        # IDOR-Schutz: nur Abos des eigenen Chats
        sub = PublicSubscription.objects.filter(pk=int(m.group(1)), account=account).first()
        _answer(query.id)
        if sub is None:
            _send(account, 'Dieses Abo gibt es nicht (mehr).')
            return
        types = list(sub.event_types)
        if EventType.MATCH_FINAL in types:
            types.remove(EventType.MATCH_FINAL)
        else:
            types.append(EventType.MATCH_FINAL)
        sub.event_types = types
        sub.save(update_fields=['event_types'])
        _cmd_list(account, 'Gespeichert. Deine Abos:')
    elif data == 'unsub_all':
        _answer(query.id)
        _cmd_stop_all(account)
    else:
        _answer(query.id)


def _chat_id(message: TelegramMessage | None) -> int | None:
    if message is None or message.chat.type != 'private':
        return None
    return message.chat.id


# ── Einstieg ─────────────────────────────────────────────────────────────────

def handle_update(update: TelegramUpdate) -> None:
    """Verarbeitet ein Update; Fehler der Bot-API werden hier abgefangen (Webhook antwortet 200)."""
    if update.my_chat_member:
        chat = update.my_chat_member.chat
        if chat.type == 'private' and update.my_chat_member.new_chat_member.status in ('kicked', 'left'):
            account = TelegramAccount.objects.filter(chat_id=chat.id).first()
            if account:
                mark_blocked(account)
        return

    if update.message:
        chat_id = _chat_id(update.message)
    elif update.callback_query:
        chat_id = _chat_id(update.callback_query.message)
    else:
        return  # unbekannter Update-Typ
    if chat_id is None or _rate_limited(chat_id):
        return

    account, _ = TelegramAccount.objects.get_or_create(chat_id=chat_id)
    if update.message:
        if update.message.text:
            _handle_command(account, update.message.text)
    else:
        _handle_callback(account, update.callback_query)
