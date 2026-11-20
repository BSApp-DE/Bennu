from django.conf import settings
from django.db import models
from django.db.models import Q


class EventType(models.TextChoices):
    MATCH_FINAL = 'MATCH_FINAL', 'Begegnung beendet'
    MATCHDAY_RESULT = 'MATCHDAY_RESULT', 'Wettkampftag-Ergebnis'
    MATCHDAY_REMINDER = 'MATCHDAY_REMINDER', 'Wettkampftag-Erinnerung'
    INTERNAL_MESSAGE = 'INTERNAL_MESSAGE', 'Interne Nachricht'


class Channel(models.TextChoices):
    TELEGRAM = 'TELEGRAM', 'Telegram'


class NotificationEvent(models.Model):
    """Fachliches Ereignis, unabhängig vom Zustellkanal. ``dedupe_key`` verhindert Doppel-Events."""

    type = models.CharField(max_length=30, choices=EventType.choices)
    league = models.ForeignKey(
        'wettkampf.Liga', null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    club = models.ForeignKey(
        'vereinsverwaltung.Verein', null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    match = models.ForeignKey(
        'wettkampf.Match', null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    match_day = models.ForeignKey(
        'wettkampf.Wettkampftag', null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    # Nur für INTERNAL_MESSAGE: Empfänger der internen Nachricht.
    recipient_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    dedupe_key = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.type} ({self.dedupe_key})'


class TelegramAccount(models.Model):
    """Telegram-Chat. Bewusst KEINE Personendaten (kein Name, keine Telefonnummer, keine E-Mail)."""

    chat_id = models.BigIntegerField(unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
        related_name='telegram_accounts',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    blocked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'TelegramAccount {self.pk}'


class PublicSubscription(models.Model):
    account = models.ForeignKey(TelegramAccount, on_delete=models.CASCADE, related_name='subscriptions')
    league = models.ForeignKey(
        'wettkampf.Liga', null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    club = models.ForeignKey(
        'vereinsverwaltung.Verein', null=True, blank=True, on_delete=models.CASCADE, related_name='+',
    )
    event_types = models.JSONField(default=list)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(league__isnull=False, club__isnull=True)
                           | Q(league__isnull=True, club__isnull=False)),
                name='publicsub_league_xor_club',
            ),
            models.UniqueConstraint(
                fields=['account', 'league'], condition=Q(league__isnull=False),
                name='publicsub_unique_account_league',
            ),
            models.UniqueConstraint(
                fields=['account', 'club'], condition=Q(club__isnull=False),
                name='publicsub_unique_account_club',
            ),
        ]


class TelegramLinkToken(models.Model):
    """Einmal-Token zum Verknüpfen eines Telegram-Chats mit einem User; nur der Hash wird gespeichert."""

    token_hash = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='telegram_link_tokens',
    )
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)


class ChannelPreference(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='channel_preferences',
    )
    channel = models.CharField(max_length=20, choices=Channel.choices)
    internal_messages = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'channel'], name='channelpref_unique_user_channel'),
        ]


class DeliveryLog(models.Model):
    """Zustellauftrag/-protokoll je Event, Kanal und Empfänger — ohne Nachrichteninhalt."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Ausstehend'
        SENT = 'SENT', 'Gesendet'
        FAILED = 'FAILED', 'Fehlgeschlagen'
        SKIPPED = 'SKIPPED', 'Übersprungen'

    event = models.ForeignKey(NotificationEvent, on_delete=models.CASCADE, related_name='deliveries')
    channel = models.CharField(max_length=20, choices=Channel.choices)
    recipient_ref = models.CharField(max_length=100)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    error_code = models.CharField(max_length=50, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['event', 'channel', 'recipient_ref'], name='deliverylog_unique_recipient',
            ),
        ]
