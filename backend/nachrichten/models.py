from django.conf import settings
from django.db import models


class Nachricht(models.Model):
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='gesendete_nachrichten',
    )
    empfaenger = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='empfangene_nachrichten',
    )
    betreff = models.CharField(max_length=255)
    text = models.TextField()
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.CASCADE, related_name='antworten',
    )
    broadcast_gruppe = models.UUIDField(null=True, blank=True, db_index=True)
    gelesen_am = models.DateTimeField(null=True, blank=True)
    erstellt_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-erstellt_am']

    def __str__(self):
        return f'{self.betreff} ({self.sender} -> {self.empfaenger})'


class Benachrichtigungseinstellung(models.Model):
    class Intervall(models.TextChoices):
        SOFORT = 'SOFORT', 'Sofort'
        STUENDLICH = 'STUENDLICH', 'Stündlich'
        TAEGLICH = 'TAEGLICH', 'Täglich'
        WOECHENTLICH = 'WOECHENTLICH', 'Wöchentlich'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='benachrichtigungseinstellung',
    )
    # Täglich statt Sofort als Default, um den Mailserver bei aktiven Threads nicht zu
    # überlasten (User-Feedback) — Sofort bleibt weiterhin wählbar.
    intervall = models.CharField(max_length=20, choices=Intervall.choices, default=Intervall.TAEGLICH)
    letzte_benachrichtigung_am = models.DateTimeField(null=True, blank=True)
    # Issue #36: default=False gilt für ALLE User (bestehend + neu) — bewusste Produktentscheidung.
    # False (neuer Standard) = Digest meldet bei jedem Lauf alle aktuell ungelesenen Nachrichten
    # erneut, bis sie gelesen sind. True (bisheriges, jetzt Opt-in-Verhalten) = nur Nachrichten,
    # die seit `letzte_benachrichtigung_am` neu erstellt wurden.
    nur_neue_nachrichten = models.BooleanField(default=False)
    # Zustellkanäle (Issue #213): Intervall und `nur_neue_nachrichten` gelten für jeden gewählten
    # Kanal gleich. Default = bisheriges Verhalten (nur Mail). Telegram ist nur wählbar, wenn ein
    # Telegram-Konto verknüpft ist (API-seitig erzwungen).
    kanal_mail = models.BooleanField(default=True)
    kanal_telegram = models.BooleanField(default=False)
    # Zustellweg des Login-Codes (Zwei-Faktor) für Benutzer ohne TOTP (Issue #215): 'MAIL' oder
    # 'TELEGRAM'. Unabhängig von den Benachrichtigungskanälen oben.
    mfa_kanal = models.CharField(max_length=10, default='MAIL')

    def __str__(self):
        return f'{self.user} ({self.intervall})'
