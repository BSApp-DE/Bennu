import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

GEBURTSJAHR_MIN = 1900

# Platzhalter nach der vollständigen DSGVO-Anonymisierung (Issue #92)
ANONYM_VORNAME = 'Anonym'
ANONYM_NACHNAME = '[DSGVO-gelöscht]'


def aktuelles_jahr() -> int:
    """Obergrenze für das Geburtsjahr (dynamisch; als Modul-Funktion, damit Migrationen sie referenzieren können)."""
    return timezone.localdate().year


class Region(models.Model):
    region_name = models.CharField(max_length=200)
    region_kuerzel = models.CharField(max_length=10)
    region_typ = models.CharField(max_length=50)
    region_uebergeordnet = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='subregionen'
    )
    logo = models.ImageField(upload_to='region_logos/', null=True, blank=True)

    class Meta:
        ordering = ['region_name']

    def __str__(self):
        return self.region_name

    def get_volles_kuerzel(self) -> str:
        """Berechnet das vollständige hierarchische Kürzel (z.B. 'DWTST' für Stuttgart unter Württemberg unter DSB)."""
        parts = [self.region_kuerzel]
        current = self
        while current.region_uebergeordnet_id is not None:
            current = Region.objects.get(pk=current.region_uebergeordnet_id)
            parts.append(current.region_kuerzel)
        return ''.join(reversed(parts))


class Verein(models.Model):
    name = models.CharField(max_length=50)
    identifier = models.CharField(max_length=20, unique=True)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name='vereine')
    website = models.URLField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    email = models.EmailField(blank=True, default='')
    gegruendet = models.SmallIntegerField(null=True, blank=True)
    logo = models.ImageField(upload_to='verein_logos/', null=True, blank=True)
    mitarbeiter = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='zugeordnete_vereine',
    )

    class Meta:
        ordering = ['name']
        permissions = [('manage_own_verein', 'Kann eigenen Verein verwalten (Sportleiter)')]

    def __str__(self):
        return self.name


class Vereinsmitglied(models.Model):
    vorname = models.CharField(max_length=50)
    nachname = models.CharField(max_length=50)
    # Datensparsamkeit (Issue #91): nur das Geburtsjahr wird gespeichert, kein volles Geburtsdatum.
    geburtsjahr = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(GEBURTSJAHR_MIN), MaxValueValidator(aktuelles_jahr)]
    )
    nationalitaet = models.CharField(max_length=2)  # ISO-2-Code
    mitgliedsnummer = models.CharField(max_length=50, unique=True)
    verein = models.ForeignKey(Verein, on_delete=models.PROTECT, related_name='mitglieder')
    beitrittsdatum = models.DateField()
    bio = models.TextField(blank=True, default='')
    foto = models.ImageField(upload_to='schuetzen/', null=True, blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='vereinsmitglied'
    )
    # DSGVO-Löschung in zwei Schritten (Issue #92): 1. Löschen eines Mitglieds mit Mannschaftseinsatz
    # anonymisiert die Personendaten, der Name bleibt (Ergebnislisten); 2. optional vollständige
    # Anonymisierung inkl. Vor-/Nachname. Die Zeitstempel sind der verlässliche Status (statt
    # des früheren Hinweises über das Präfix `DSGVO-` der Mitgliedsnummer).
    dsgvo_geloescht_am = models.DateTimeField(null=True, blank=True)
    vollstaendig_anonymisiert_am = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['nachname', 'vorname']

    def __str__(self):
        return f'{self.vorname} {self.nachname}'


class VereinsEinladung(models.Model):
    ROLLE_CHOICES = [('Sportleiter', 'Sportleiter'), ('Ausrichter', 'Ausrichter')]
    ABLAUF_TAGE = 7

    verein = models.ForeignKey(Verein, on_delete=models.CASCADE, related_name='einladungen')
    email = models.EmailField()
    rolle = models.CharField(max_length=50, choices=ROLLE_CHOICES)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    eingeladen_von = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name='versendete_einladungen',
    )
    erstellt_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [['verein', 'email']]

    def ist_abgelaufen(self) -> bool:
        from datetime import timedelta
        return timezone.now() > self.erstellt_am + timedelta(days=self.ABLAUF_TAGE)

    def __str__(self):
        return f'{self.email} → {self.verein.name} ({self.rolle})'
