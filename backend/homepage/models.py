from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone


class HomepageConfig(models.Model):
    widgets = models.JSONField(default=list)

    class Meta:
        verbose_name = 'Homepage-Konfiguration'

    @classmethod
    def get_singleton(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={'widgets': []})
        return obj


class HomepageWidgetBild(models.Model):
    """Titelbild eines Textblock-Widgets. Separates Model, da Widgets nur als JSON-Blob
    in HomepageConfig.widgets liegen (keine eigenen DB-Zeilen pro Widget)."""
    widget_id = models.CharField(max_length=64, unique=True)
    bild = models.ImageField(upload_to='homepage_widgets/')

    class Meta:
        verbose_name = 'Homepage-Widget-Titelbild'


class NewsBeitrag(models.Model):
    """Startseiten-News (Issue #97). Eigenes Modell, da viele datierte Einträge nicht in den
    JSON-Blob HomepageConfig.widgets passen."""
    titel = models.CharField(max_length=150)
    text = models.TextField()  # HTML, serverseitig mit nh3 bereinigt
    veroeffentlicht_am = models.DateField(default=timezone.localdate)
    bild = models.ImageField(upload_to='news/', null=True, blank=True)
    erstellt_von = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )
    erstellt_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-veroeffentlicht_am', '-id']
        verbose_name = 'News-Beitrag'
        verbose_name_plural = 'News-Beiträge'

    def __str__(self):
        return self.titel


class AboutEintrag(models.Model):
    """Eintrag im Zeitstrahl der About-Seite (Issue #220). Nur vom Admin gepflegt."""
    datum = models.DateField()
    titel = models.CharField(max_length=150)
    text = models.TextField()  # HTML, serverseitig mit nh3 bereinigt
    erstellt_von = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )
    erstellt_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-datum', '-id']
        verbose_name = 'About-Eintrag'
        verbose_name_plural = 'About-Einträge'

    def __str__(self):
        return self.titel


class LigaBericht(models.Model):
    """Zeitungsbericht zu einer Liga (Issue #150). Zuständig für Anlegen/Ändern/Löschen sind der
    Admin und die (Co-)Verantwortlichen der Liga. Wer zuletzt bearbeitet hat, wird nur in der
    Verwaltung ausgeliefert, nie öffentlich."""
    liga = models.ForeignKey('wettkampf.Liga', on_delete=models.CASCADE, related_name='berichte')
    titel = models.CharField(max_length=150)
    # Optionaler Anreiztext für die Berichtskarten (reiner Text); leer = automatischer Auszug
    teaser = models.CharField(max_length=250, blank=True, default='')
    # Automatischer Auszug aus dem Text, beim Speichern berechnet (Security-Review M1): so muss der
    # öffentliche Lesepfad den Volltext nie bereinigen. Leer bei Altdaten → Fallback auf Berechnung.
    auszug = models.CharField(max_length=250, blank=True, default='')
    text = models.TextField()  # HTML, serverseitig mit nh3 bereinigt
    veroeffentlicht_am = models.DateField(default=timezone.localdate)
    bild = models.ImageField(upload_to='liga_berichte/', null=True, blank=True)
    # Autor mit redaktioneller Verantwortung (Issue #157); leer nur bei Altberichten
    autor = models.CharField(max_length=100, blank=True, default='')
    quelle = models.CharField(max_length=150, blank=True, default='')
    quelle_url = models.URLField(blank=True, default='')
    erstellt_von = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )
    zuletzt_bearbeitet_von = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )
    erstellt_am = models.DateTimeField(auto_now_add=True)
    zuletzt_bearbeitet_am = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-veroeffentlicht_am', '-id']
        verbose_name = 'Liga-Bericht'
        verbose_name_plural = 'Liga-Berichte'

    def __str__(self):
        return self.titel


@receiver(post_delete, sender=LigaBericht)
def _bericht_bilddatei_entfernen(sender, instance, **kwargs):
    """Die Bilddatei wird bei jedem Löschen entfernt — auch wenn der Bericht per Kaskade mit seiner
    Liga verschwindet (Security-Review N7, Issue #164). Nach dem Commit, damit ein Rollback die
    Datei nicht verwaist zurücklässt."""
    if instance.bild:
        storage, name = instance.bild.storage, instance.bild.name
        transaction.on_commit(lambda: storage.delete(name))
