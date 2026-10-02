from django.conf import settings
from django.db import models


class BenutzerAenderung(models.Model):
    """Issue #77 — Änderungsprotokoll für Benutzer (wer, was, wann).

    FKs sind SET_NULL, Namen werden als Schnappschuss mitgespeichert — Einträge bleiben
    nach dem Löschen von Benutzer/Akteur/Verein lesbar und werden nie automatisch gelöscht.
    """

    class Aktion(models.TextChoices):
        VEREIN_ZUGEORDNET = 'verein_zugeordnet'
        VEREIN_ENTFERNT = 'verein_entfernt'
        ROLLE_HINZUGEFUEGT = 'rolle_hinzugefuegt'
        ROLLE_ENTFERNT = 'rolle_entfernt'
        STAFF_GEAENDERT = 'staff_geaendert'
        AKTIV_GEAENDERT = 'aktiv_geaendert'
        BENUTZER_ANGELEGT = 'benutzer_angelegt'
        BENUTZER_GELOESCHT = 'benutzer_geloescht'
        TOTP_ZURUECKGESETZT = 'totp_zurueckgesetzt'

    benutzer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name='aenderungen',
    )
    benutzer_name = models.CharField(max_length=150)
    akteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name='durchgefuehrte_aenderungen',
    )
    akteur_name = models.CharField(max_length=150, blank=True)
    zeitpunkt = models.DateTimeField(auto_now_add=True, db_index=True)
    aktion = models.CharField(max_length=30, choices=Aktion.choices)
    verein = models.ForeignKey(
        'vereinsverwaltung.Verein', null=True, on_delete=models.SET_NULL,
        related_name='+',
    )
    verein_name = models.CharField(max_length=255, blank=True)
    rolle = models.CharField(max_length=255, blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-zeitpunkt', '-id']
        indexes = [
            models.Index(fields=['benutzer']),
            models.Index(fields=['aktion']),
        ]

    def __str__(self):
        return f'{self.zeitpunkt:%Y-%m-%d %H:%M} {self.aktion} {self.benutzer_name}'
