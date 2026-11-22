"""Telegram als Zustellkanal (Issue #212): Empfänger-Auflösung und Versand."""
from urllib.parse import urlsplit, urlunsplit

from django.db.models import Q

from nachrichten.models import Benachrichtigungseinstellung
from wettkampf.models import Mannschaft, Match

from ..bot import mark_blocked
from ..config import telegram_enabled
from ..models import Channel as ChannelKey
from ..models import EventType, PublicSubscription, TelegramAccount
from . import telegram
from .base import Channel, DeliverySkipped, Notice, RateLimited, Recipient, RecipientBlocked


def participating_club_ids(event) -> set[int]:
    """Vereine, die vom Ereignis betroffen sind: beide Teams der Begegnung bzw. alle Teams
    der Veranstaltung des Wettkampftags (Verein-Abos gelten nur bei Teilnahme)."""
    if event.match_id:
        match = event.match
        return set(
            Match.objects.filter(
                wettkampftag_id=match.wettkampftag_id, nr=match.nr, begegnung=match.begegnung,
                mannschaft__isnull=False,
            ).values_list('mannschaft__verein_id', flat=True)
        )
    if event.match_day_id:
        return set(
            Mannschaft.objects.filter(veranstaltung_id=event.match_day.veranstaltung_id)
            .values_list('verein_id', flat=True)
        )
    return set()


PUBLIC_BASE_URL = 'https://liga.bsapp.de'
_LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1'}


def _public_url(url: str) -> str:
    """Telegram lehnt Link-Buttons auf localhost ab — dann gilt die öffentliche Basis-URL."""
    parts = urlsplit(url)
    if parts.hostname in _LOCAL_HOSTS:
        base = urlsplit(PUBLIC_BASE_URL)
        return urlunsplit((base.scheme, base.netloc, parts.path, parts.query, parts.fragment))
    return url


class TelegramChannel(Channel):
    key = ChannelKey.TELEGRAM

    def is_enabled(self) -> bool:
        return telegram_enabled()

    def resolve_recipients(self, event) -> list[Recipient]:
        if event.type == EventType.INTERNAL_MESSAGE:
            return self._internal_recipients(event)
        target = Q(pk__in=[])
        if event.league_id:
            target |= Q(league_id=event.league_id)
        club_ids = participating_club_ids(event) | ({event.club_id} if event.club_id else set())
        if club_ids:
            target |= Q(club_id__in=club_ids)
        subs = PublicSubscription.objects.filter(
            target, confirmed_at__isnull=False, account__blocked_at__isnull=True,
        )
        account_ids = {s.account_id for s in subs if event.type in s.event_types}
        return [Recipient(self.key, str(pk)) for pk in sorted(account_ids)]

    def _internal_recipients(self, event) -> list[Recipient]:
        if not event.recipient_user_id:
            return []
        opted_in = Benachrichtigungseinstellung.objects.filter(
            user_id=event.recipient_user_id, kanal_telegram=True,
        ).exists()
        if not opted_in:
            return []
        accounts = TelegramAccount.objects.filter(
            user_id=event.recipient_user_id, blocked_at__isnull=True,
        ).order_by('pk')
        return [Recipient(self.key, str(a.pk)) for a in accounts]

    def send(self, recipient: Recipient, notice: Notice) -> None:
        account = TelegramAccount.objects.filter(pk=int(recipient.ref)).first()
        if account is None or account.blocked_at is not None:
            raise DeliverySkipped()
        button = None
        if notice.url:
            label = 'Zu den Nachrichten' if notice.url.rstrip('/').endswith('/nachrichten') else 'Zu den Details'
            button = (label, _public_url(notice.url))
        try:
            telegram.send_message(account.chat_id, notice.text, url_button=button)
        except telegram.TelegramBlocked:
            mark_blocked(account)
            raise RecipientBlocked() from None
        except telegram.TelegramRateLimited as e:
            raise RateLimited(e.retry_after) from None
