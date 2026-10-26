import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class UserTOTP(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='totp',
    )
    secret = models.CharField(max_length=64)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'TOTP {self.user.username} ({"aktiv" if self.is_active else "ausstehend"})'


def _reset_token_ablauf_zeit() -> 'timezone.datetime':
    return timezone.now() + timedelta(hours=1)


class PasswortResetToken(models.Model):
    """Issue #121 — Self-Service-Passwort-Reset. Analog zu VereinsEinladung (UUID-Token), aber
    mit fester 1h-Gültigkeit und explizitem `verwendet`-Flag statt Löschen nach Gebrauch (damit
    ein wiederverwendeter Link eindeutig als "bereits verwendet" statt "nicht gefunden" erkennbar
    bleibt — beide Fälle liefern der API nach außen aber identisch `valid: false`)."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='passwort_reset_tokens',
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    erstellt_am = models.DateTimeField(auto_now_add=True)
    ablauf_zeit = models.DateTimeField(default=_reset_token_ablauf_zeit)
    verwendet = models.BooleanField(default=False)

    def ist_gueltig(self) -> bool:
        return not self.verwendet and self.ablauf_zeit > timezone.now()

    def __str__(self):
        return f'PasswortReset {self.user.username} ({"verwendet" if self.verwendet else "offen"})'


class AktiveRolle(models.Model):
    """Issue #110 — zuletzt gewählte Rolle eines Users (Rollenwechsel), serverseitig gespeichert."""

    class Rolle(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        LIGALEITER = 'LIGALEITER', 'Ligaleiter'
        SPORTLEITER = 'SPORTLEITER', 'Sportleiter'
        AUSRICHTER = 'AUSRICHTER', 'Ausrichter'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='aktive_rolle',
    )
    rolle = models.CharField(max_length=20, choices=Rolle.choices)
    aktualisiert_am = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.user.username}: {self.rolle}'
