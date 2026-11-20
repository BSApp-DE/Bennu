import datetime
import hashlib
import secrets
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Disziplin(models.Model):
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Liga(models.Model):
    class Modus(models.IntegerChoices):
        SATZSYSTEM = 1, 'Satzsystem'
        KOSYSTEM = 2, 'KO-System'

    name = models.CharField(max_length=200)
    region = models.ForeignKey(
        'vereinsverwaltung.Region', on_delete=models.PROTECT, related_name='ligen'
    )
    disziplin = models.ForeignKey(Disziplin, on_delete=models.PROTECT, related_name='ligen')
    uebergeordnete_liga = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='unterligen'
    )
    verantwortlicher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='verwaltete_ligen',
    )
    co_verantwortliche = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='co_verwaltete_ligen',
    )
    beschreibung = models.TextField(blank=True, default='')
    logo = models.ImageField(upload_to='liga_logos/', null=True, blank=True)
    modus = models.IntegerField(choices=Modus.choices, default=Modus.SATZSYSTEM)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class LigaDatei(models.Model):
    liga = models.ForeignKey(Liga, on_delete=models.CASCADE, related_name='dateien')
    name = models.CharField(max_length=200)
    datei = models.FileField(upload_to='liga_dateien/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.liga.name} — {self.name}'


class Veranstaltung(models.Model):
    class Phase(models.IntegerChoices):
        GEPLANT = 1, 'Geplant'
        LAUFEND = 2, 'Laufend'
        ABGESCHLOSSEN = 3, 'Abgeschlossen'

    name = models.CharField(max_length=200)
    sportjahr = models.PositiveIntegerField()
    liga = models.ForeignKey(Liga, on_delete=models.PROTECT, related_name='veranstaltungen')
    meldedeadline = models.DateField()
    groesse = models.IntegerField(choices=[(4, '4'), (6, '6'), (8, '8')])
    phase = models.IntegerField(choices=Phase.choices, default=Phase.GEPLANT)
    custom_spielplan = models.JSONField(
        null=True, blank=True, default=None,
        help_text='Abweichendes Spielplan-Template als [[nr, beg, home_pos, away_pos], ...]'
    )
    # Issue #14: Grundlage für die Startgeld-Abrechnung. Optional mit Default 0 — bestehende
    # Veranstaltungen funktionieren ohne Migrationsfehler weiter, der Ligaleiter trägt den
    # Betrag nachträglich ein. Gesamtbetrag pro Mannschaft = startgeld * Anzahl Wettkampftage.
    startgeld = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    # Issue #195 — Anzahl der Auf- und Abstiegsplätze der Veranstaltung (je Veranstaltung vom
    # Ligaleiter/Admin gepflegt, nicht vom Besucher). Grundlage für die Auf-/Abstiegswahrscheinlichkeit
    # im Saison-Simulator. Aufsteiger = die ersten, Absteiger = die letzten Plätze der Tabelle.
    aufstiegsplaetze = models.PositiveSmallIntegerField(default=0)
    abstiegsplaetze = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['-sportjahr', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['liga', 'sportjahr'], name='unique_liga_sportjahr'
            )
        ]

    def __str__(self):
        return f'{self.name} ({self.sportjahr})'


class SaisonSimulation(models.Model):
    """Gespeichertes Ergebnis des Saison-Simulators (Issue #196).

    Wird vom Huey-Job `wettkampf.tasks.simuliere_saison` geschrieben, der öffentliche Endpoint liest
    nur diese Zeile. `ergebnis` ist ein JSON-Objekt: entweder ``{"reason": "not_enough_data"}``
    oder ``{"promotion_places", "relegation_places", "teams": [...]}`` (siehe
    `saison_simulation.berechne_saison_simulation`). Keine Zeile = noch nicht berechnet.
    """
    veranstaltung = models.OneToOneField(
        Veranstaltung, on_delete=models.CASCADE, related_name='saison_simulation'
    )
    berechnet_am = models.DateTimeField()
    datenstand_tag = models.PositiveIntegerField(null=True, blank=True)
    anzahl_laeufe = models.PositiveIntegerField(default=0)
    ergebnis = models.JSONField(default=dict)

    def __str__(self):
        return f'Saison-Simulation {self.veranstaltung_id}'


class Wettkampftag(models.Model):
    veranstaltung = models.ForeignKey(
        Veranstaltung, on_delete=models.CASCADE, related_name='wettkampftage'
    )
    tag = models.PositiveIntegerField()
    datum = models.DateField()
    strasse = models.CharField(max_length=200, blank=True, default='')
    plz = models.CharField(max_length=10, blank=True, default='')
    ortsname = models.CharField(max_length=200, blank=True, default='')
    ortsinfo = models.CharField(max_length=200, blank=True, default='')
    beginn = models.CharField(max_length=10, blank=True, default='')
    ausrichter = models.ForeignKey(
        'vereinsverwaltung.Verein',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='ausgerichtete_wettkampftage',
    )
    # Issue #72 — Der Ausrichter-Verein kann als Austragungsort eingetragen sein, ohne dass seine
    # Benutzer den Tag durchführen dürfen (dann übernimmt der Ligaleiter die Durchführung).
    ausrichter_berechtigt = models.BooleanField(default=True)
    # Issue #200 — QR-Link-Template für Schusszettel; überlebt neue PINs und das Trennen von Apps.
    app_link = models.URLField(max_length=500, blank=True, null=True)

    class Meta:
        ordering = ['tag']
        permissions = [('run_wettkampftag', 'Kann Wettkampftag als Ausrichter durchführen')]
        constraints = [
            models.UniqueConstraint(
                fields=['veranstaltung', 'tag'], name='unique_veranstaltung_tag'
            )
        ]

    def __str__(self):
        return f'Tag {self.tag} – {self.veranstaltung}'


class Mannschaft(models.Model):
    verein = models.ForeignKey(
        'vereinsverwaltung.Verein', on_delete=models.CASCADE, related_name='mannschaften'
    )
    sportjahr = models.PositiveIntegerField()
    nummer = models.PositiveSmallIntegerField(default=1)
    veranstaltung = models.ForeignKey(
        Veranstaltung, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='mannschaften'
    )
    disziplin = models.ForeignKey(
        Disziplin, null=True, blank=True, on_delete=models.PROTECT,
        related_name='mannschaften'
    )
    startposition = models.PositiveSmallIntegerField(null=True, blank=True)
    nummer_fixiert = models.BooleanField(default=False)
    beschreibung = models.TextField(blank=True, default='')
    foto = models.ImageField(upload_to='mannschaft_fotos/', null=True, blank=True)

    class Meta:
        ordering = ['-sportjahr', 'nummer']

    def __str__(self):
        return f'{self.verein.name} {self.nummer} ({self.sportjahr})'


class Match(models.Model):
    wettkampftag = models.ForeignKey(Wettkampftag, on_delete=models.CASCADE, related_name='matches')
    nr = models.PositiveSmallIntegerField()
    begegnung = models.PositiveSmallIntegerField()
    mannschaft = models.ForeignKey(
        Mannschaft, null=True, blank=True, on_delete=models.SET_NULL, related_name='matches'
    )
    scheibennummer = models.PositiveSmallIntegerField()
    satzpunkte = models.IntegerField(null=True, blank=True)
    matchpunkte = models.IntegerField(null=True, blank=True)
    strafpunkte_satz1 = models.IntegerField(default=0)
    strafpunkte_satz2 = models.IntegerField(default=0)
    strafpunkte_satz3 = models.IntegerField(default=0)
    strafpunkte_satz4 = models.IntegerField(default=0)
    strafpunkte_satz5 = models.IntegerField(default=0)
    bracket_parent_home = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='bracket_children_home'
    )
    bracket_parent_away = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='bracket_children_away'
    )
    vorteil_heim = models.BooleanField(null=True, blank=True)

    class Meta:
        ordering = ['nr', 'scheibennummer']
        constraints = [
            models.UniqueConstraint(
                fields=['wettkampftag', 'nr', 'scheibennummer'],
                name='unique_match_scheibe',
            )
        ]

    def __str__(self):
        return f'Match {self.nr}/{self.begegnung} – {self.wettkampftag}'

    @property
    def stechen_ausstehend(self) -> bool:
        return self.satzpunkte == 5 and self.matchpunkte is None and self.vorteil_heim is None


class MannschaftVorteil(models.Model):
    """Manueller Tabellen-Vorteil bei Gleichstand (Matchpunkte + Satzdifferenz),
    gebunden an einen einzelnen Wettkampftag (kein automatisches Fortbestehen)."""
    wettkampftag = models.ForeignKey(
        Wettkampftag, on_delete=models.CASCADE, related_name='mannschaft_vorteile'
    )
    mannschaft = models.ForeignKey(
        Mannschaft, on_delete=models.CASCADE, related_name='vorteile'
    )
    erstellt_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['wettkampftag', 'mannschaft'], name='unique_vorteil_je_wettkampftag_mannschaft'
            )
        ]

    def __str__(self):
        return f'Vorteil: {self.mannschaft} @ {self.wettkampftag}'


class Mannschaftsmitglied(models.Model):
    mannschaft = models.ForeignKey(
        Mannschaft, on_delete=models.CASCADE, related_name='mitglieder'
    )
    vereinsmitglied = models.ForeignKey(
        'vereinsverwaltung.Vereinsmitglied', on_delete=models.PROTECT,
        related_name='mannschaftsmitgliedschaften'
    )
    rueckennummer = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['rueckennummer', 'vereinsmitglied__nachname']
        constraints = [
            models.UniqueConstraint(
                fields=['mannschaft', 'vereinsmitglied'],
                name='unique_mitglied_mannschaft',
            )
        ]

    def __str__(self):
        return f'{self.vereinsmitglied} → {self.mannschaft}'


class Passe(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name='passen')
    mannschaftsmitglied = models.ForeignKey(
        Mannschaftsmitglied, on_delete=models.PROTECT, related_name='passen'
    )
    lfd_nr = models.PositiveSmallIntegerField()
    ringzahl_pfeil1 = models.IntegerField(null=True, blank=True)
    ringzahl_pfeil2 = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ['lfd_nr']
        constraints = [
            models.UniqueConstraint(
                fields=['match', 'mannschaftsmitglied', 'lfd_nr'],
                name='unique_passe',
            )
        ]

    def __str__(self):
        return f'Passe {self.lfd_nr} – {self.mannschaftsmitglied}'


PIN_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
PIN_LENGTH = 6
PIN_VALID_MINUTES = 30


class WettkampftagPin(models.Model):
    """
    Einmal-PIN (Issue #200) für die Verbindung einer externen App.

    Pro Wettkampftag existiert höchstens ein offener PIN. Er wird beim Einlösen
    (``POST /extern/auth``) gelöscht und gegen eine ``WettkampftagToken``-Verbindung getauscht.
    """
    wettkampftag = models.OneToOneField(
        Wettkampftag, on_delete=models.CASCADE, related_name='pin'
    )
    code = models.CharField(max_length=8, unique=True)
    valid_until = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+'
    )

    @classmethod
    def create_for(cls, wettkampftag: 'Wettkampftag', user) -> 'WettkampftagPin':
        """Neuer, ungespeicherter PIN; Eindeutigkeit über alle PINs wird beim Speichern erzwungen."""
        code = ''.join(secrets.choice(PIN_ALPHABET) for _ in range(PIN_LENGTH))
        return cls(
            wettkampftag=wettkampftag,
            code=code,
            valid_until=timezone.now() + datetime.timedelta(minutes=PIN_VALID_MINUTES),
            created_by=user,
        )

    @property
    def is_valid(self) -> bool:
        return timezone.now() <= self.valid_until

    def __str__(self):
        return f'PIN für {self.wettkampftag}'


class WettkampftagToken(models.Model):
    """
    Verbindung einer externen App (digitale Treffererfassung), Issue #200.

    Eine Zeile je verbundener App mit eigenem Bearer-Token, gültig bis 23:59 Uhr des Tages
    nach dem Wettkampftag. Entsteht beim Einlösen eines ``WettkampftagPin``.
    """
    wettkampftag = models.ForeignKey(
        Wettkampftag, on_delete=models.CASCADE, related_name='access_tokens'
    )
    token = models.CharField(max_length=64, unique=True)
    geraetename = models.CharField(max_length=80, blank=True, default='')
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    connected_since = models.DateTimeField(default=timezone.now)
    last_active = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+'
    )

    @classmethod
    def create_for(cls, wettkampftag: 'Wettkampftag', user) -> 'WettkampftagToken':
        expiry_date = wettkampftag.datum + datetime.timedelta(days=1)
        expires_at = timezone.make_aware(
            datetime.datetime.combine(expiry_date, datetime.time(23, 59, 59))
        )
        return cls(
            wettkampftag=wettkampftag,
            token=secrets.token_urlsafe(32),
            expires_at=expires_at,
            created_by=user,
        )

    @property
    def is_valid(self) -> bool:
        return timezone.now() <= self.expires_at

    @property
    def fingerprint(self) -> str:
        """Kurzfingerprint (letzte 4 Hex-Zeichen von sha256(token)) zur Wiedererkennung ohne Token-Preisgabe."""
        return hashlib.sha256(self.token.encode()).hexdigest()[-4:].upper()

    def __str__(self):
        return f'Verbindung {self.geraetename or self.fingerprint} für {self.wettkampftag}'


class AltdatenMapping(models.Model):
    """Tracks imported records for idempotent re-imports.

    Maps old system IDs (bogenliga.de MariaDB) to new system IDs (BSApp - Bennu Django).
    The unique_together constraint on (import_quelle, tabelle, alt_id) ensures that
    re-running the import on the same dump produces zero new objects.
    """

    import_quelle = models.CharField(max_length=255)
    tabelle = models.CharField(max_length=100)
    alt_id = models.IntegerField()
    neu_id = models.IntegerField()
    neu_typ = models.CharField(max_length=100)

    class Meta:
        unique_together = [['import_quelle', 'tabelle', 'alt_id']]
        verbose_name = 'Altdaten-Mapping'
        verbose_name_plural = 'Altdaten-Mappings'
        indexes = [
            models.Index(fields=['import_quelle', 'tabelle']),
            models.Index(fields=['neu_typ', 'neu_id']),
        ]

    def __str__(self):
        return f'{self.tabelle}:{self.alt_id} → {self.neu_typ}:{self.neu_id}'


class DruckVorlage(models.Model):
    """PDFme-Vorlage für ein Druckdokument (Rückennummern, Urkunden, ...).

    ist_standard markiert seedbare System-Vorlagen: nicht direkt editierbar/löschbar,
    stattdessen per /duplizieren als privater Ausgangspunkt kopierbar. owner ist bei
    solchen System-Vorlagen None (kein echter Benutzer-Account nötig für Seed-Daten).
    """

    class DokumentTyp(models.TextChoices):
        RUECKENNUMMERN = 'rueckennummern', 'Rückennummern'
        LIZENZEN = 'lizenzen', 'Lizenzen'
        SETZLISTE = 'setzliste', 'Setzliste'
        BOGENKONTROLLLISTE = 'bogenkontrollliste', 'Bogenkontrollliste'
        MELDEZETTEL = 'meldezettel', 'Meldezettel'
        ERGEBNISLISTE = 'ergebnisliste', 'Ergebnisliste'
        SCHUSSZETTEL = 'schusszettel', 'Schusszettel'
        URKUNDE = 'urkunde', 'Urkunde'
        MANNSCHAFTSSCHILD = 'mannschaftsschild', 'Mannschaftsschild'
        ABRECHNUNG = 'abrechnung', 'Abrechnung'
        FINALBAUM = 'finalbaum', 'Finalbaum'
        AUSHANG = 'aushang', 'Aushang'

    class Sichtbarkeit(models.TextChoices):
        PRIVAT = 'privat', 'Privat'
        OEFFENTLICH = 'oeffentlich', 'Öffentlich'

    name = models.CharField(max_length=100)
    dokument_typ = models.CharField(max_length=30, choices=DokumentTyp.choices)
    sichtbarkeit = models.CharField(
        max_length=12, choices=Sichtbarkeit.choices, default=Sichtbarkeit.PRIVAT
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='druckvorlagen',
        null=True, blank=True,
    )
    template_json = models.JSONField()
    ist_standard = models.BooleanField(default=False)
    erstellt_am = models.DateTimeField(auto_now_add=True)
    aktualisiert_am = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['dokument_typ', 'name']

    def __str__(self):
        return f'{self.name} ({self.get_dokument_typ_display()})'


class VeranstaltungDruckVorlage(models.Model):
    """Veranstaltungsbezogene Standardvorlage je Dokumenttyp (Issue #95).

    Sportleiter und Ausrichter dürfen keine Druckvorlage auswählen — für sie greift
    automatisch die hier hinterlegte Vorlage, sonst der globale `ist_standard`-Fallback.
    Ligaleiter/Admin (mit `change_druckvorlage`) sind davon unberührt und behalten die
    freie Auswahl.
    """
    veranstaltung = models.ForeignKey(
        Veranstaltung, on_delete=models.CASCADE, related_name='standard_vorlagen'
    )
    dokument_typ = models.CharField(max_length=30, choices=DruckVorlage.DokumentTyp.choices)
    vorlage = models.ForeignKey(DruckVorlage, on_delete=models.CASCADE, related_name='veranstaltungen')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['veranstaltung', 'dokument_typ'], name='unique_veranstaltung_dokument_typ'
            )
        ]

    def __str__(self):
        return f'{self.veranstaltung} — {self.get_dokument_typ_display()}: {self.vorlage.name}'
