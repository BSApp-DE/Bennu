from django.conf import settings
from django.db import models


class KiNutzung(models.Model):
    """Ein KI-Aufruf (Issue #154) als Grundlage für das Budget pro User und Periode.

    `user` und `liga` sind `SET_NULL`: Die Abrechnungsdaten bleiben beim Löschen eines Users oder
    einer Liga erhalten, verlieren dabei aber den Personenbezug. Zeilen mit Status `fehler`
    (Reservierung vor dem Call bzw. fehlgeschlagener Call) zählen nicht zum Verbrauch."""

    class Status(models.TextChoices):
        OK = 'ok', 'ok'
        FEHLER = 'fehler', 'fehler'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='ki_nutzungen',
    )
    liga = models.ForeignKey(
        'wettkampf.Liga', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )
    zeitpunkt = models.DateTimeField(auto_now_add=True, db_index=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    kosten_eur = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.FEHLER)

    class Meta:
        ordering = ['-zeitpunkt']
        indexes = [models.Index(fields=['user', 'zeitpunkt'])]
        verbose_name = 'KI-Nutzung'
        verbose_name_plural = 'KI-Nutzungen'

    def __str__(self):
        return f'KI-Nutzung {self.zeitpunkt:%Y-%m-%d %H:%M} ({self.status})'
