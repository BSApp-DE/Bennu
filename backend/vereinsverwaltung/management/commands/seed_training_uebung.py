"""
Management-Command: python manage.py seed_training_uebung <1-8|4b>

Setzt eine Trainingsinstanz komplett zurück und stellt den Ausgangszustand VOR einer
bestimmten Schulungsübung her (siehe `training/uebungen/`). Dadurch kann jede Gruppe jede
Übung mit passenden Daten starten, auch wenn eine vorherige Übung nicht geklappt hat.

Ablauf:
  1. Alle fachlichen Daten löschen (Ergebnisse, Veranstaltungen, Mannschaften, Ligen, Vereine,
     Mitglieder, Regionen, Nachrichten). Demo-User, Rollen und Druckvorlagen bleiben erhalten,
     damit laufende Browser-Sitzungen weiter gültig sind.
  2. `seed_training` neu ausführen (Region, Liga, 7 Vereine à 5 Schützen, Demo-User, Widget).
  3. Je nach Übung Veranstaltung, Mannschaften, Spielplan und Ergebnisse aufbauen.

Zustand vor Übung …
  1–3  Basis (keine Veranstaltung)
  4    Veranstaltung (4er-Liga, Geplant), 2 Wettkampftage; 3 Mannschaften im Pool, die vierte
       (Verein 1) melden die Teilnehmer selbst
  4b   Veranstaltung (4er-Liga, Geplant, ohne Mannschaften) + Liga darüber und Liga darunter,
       alle drei mit abgeschlossener Vorjahressaison (Tabelle, Kader) zum „Aus Vorjahr übernehmen“
  5    4 Mannschaften der Veranstaltung zugeordnet (Geplant), noch keine Startaufstellung
  6    Phase Laufend, Startaufstellung + Spielplan für Tag 1, noch keine Ergebnisse
  7    wie 6, Runde 1–3 von Tag 1 sind ausgewertet
  8    wie 6, alle 6 Runden von Tag 1 sind ausgewertet

Termine sind relativ zum heutigen Tag gesetzt (Tag 1 = heute, damit das ±1-Tag-Zeitfenster
des Ausrichters passt), das Sportjahr ist das aktuelle Kalenderjahr.

Guard: nur mit DEBUG=True und gesetztem TRAINING_PASSWORD (wie `seed_training`).
"""

from collections import defaultdict
from datetime import date, timedelta
from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from einstellungen.models import AppSetting
from nachrichten.models import Nachricht
from vereinsverwaltung.models import Region, Verein, VereinsEinladung, Vereinsmitglied
from wettkampf.api._constants import _SPIELPLAENE
from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import (
    Disziplin,
    Liga,
    LigaDatei,
    Mannschaft,
    MannschaftVorteil,
    Mannschaftsmitglied,
    Match,
    Passe,
    Veranstaltung,
    VeranstaltungDruckVorlage,
    Wettkampftag,
    WettkampftagPin,
    WettkampftagToken,
)
from ._training_daten import begegnung_saetze
from .seed_training import NACHNAMEN, VORNAMEN

UEBUNGEN = ['1', '2', '3', '4', '4b', '5', '6', '7', '8']

# Verein-Index (0-basiert, Reihenfolge wie `seed_training.VEREIN_NAMEN`) → Kadergröße.
# Verein 1 stellt die Teilnehmer-Mannschaft aus Übung 4; die Kader sind bewusst 4 und 5 groß
# (nur 3 Schützen je Begegnung, der Rest ist Ersatz/Nachmeldung).
KADER_GROESSE = {0: 4, 1: 5, 2: 4, 3: 5}
LIGA_GROESSE = 4

# Ab dieser Übung stehen die Zustände:
POOL_AB = 4          # Veranstaltung existiert, Mannschaften noch nicht zugeordnet
ZUGEORDNET_AB = 5    # alle 4 Mannschaften in der Veranstaltung
LAUFEND_AB = 6       # Phase Laufend, Startaufstellung + Spielplan Tag 1

RUNDEN_FERTIG = {7: 3, 8: 6}

# Übung 4b („Aus Vorjahr übernehmen“): Die Reihenfolge einer Liste ist die Startposition. Weil die
# Ergebnisse fest vorgegeben sind, ergibt sich daraus in jeder Liga dieselbe Endtabelle:
# Platz 1 = Startposition 4, Platz 2 = 1, Platz 3 = 2, Platz 4 = 3.
#   eigene Liga: 1 SC Demobogen, 2 SV Trainingsheim, 3 BSC Übungsplatz, 4 Schützenverein Lehrgang
#   Oberliga:    1 Bogensportclub Musterstadt … 4 TSV Gipfelstürmer (Absteiger)
#   Unterliga:   1 ASV Feldmark (Aufsteiger) … 4 SG Waldrand
OBERLIGA_NAME = 'Trainings-Oberliga Recurve'
UNTERLIGA_NAME = 'Trainings-Unterliga Recurve'
OBERLIGA_VEREINE = ['TRAIN005', 'TRAIN006', 'TRAIN008', 'TRAIN007']
UNTERLIGA_VEREINE = ['TRAIN009', 'TRAIN010', 'TRAIN011', 'TRAIN012']
EIGENE_LIGA_VEREINE = ['TRAIN001', 'TRAIN002', 'TRAIN003', 'TRAIN004']
NEUE_VEREINE = {
    'TRAIN008': 'TSV Gipfelstürmer',
    'TRAIN009': 'SC Talblick',
    'TRAIN010': 'BSV Flussaue',
    'TRAIN011': 'SG Waldrand',
    'TRAIN012': 'ASV Feldmark',
}


class Command(BaseCommand):
    help = 'Setzt die Trainingsinstanz zurück und stellt den Ausgangszustand für eine Übung her.'

    def add_arguments(self, parser):
        parser.add_argument('uebung', choices=UEBUNGEN, help='Übungsnummer 1–8 oder 4b')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'seed_training_uebung darf nur im DEBUG-Modus ausgeführt werden (DEBUG=True).'
            )
        uebung = options['uebung']
        stufe = 4 if uebung == '4b' else int(uebung)

        with transaction.atomic():
            self._wipe()
            # seed_training prüft TRAINING_PASSWORD selbst; seine Ausgabe unterdrücken wir.
            call_command('seed_training', stdout=StringIO())
            sportjahr = date.today().year
            AppSetting.set('aktuelles_sportjahr', str(sportjahr))
            if stufe >= POOL_AB:
                self._baue_wettkampfzustand(stufe, sportjahr, vorjahr=(uebung == '4b'))

        self.stdout.write(
            self.style.SUCCESS(f'✓ Trainingsinstanz zurückgesetzt — Ausgangszustand vor Übung {uebung}.')
        )

    # ── Reset ────────────────────────────────────────────────────────────────

    def _wipe(self):
        """Löscht alle fachlichen Daten in FK-sicherer Reihenfolge. User/Rollen/Vorlagen bleiben."""
        for model in (
            Passe,
            Match,
            MannschaftVorteil,
            WettkampftagPin,
            WettkampftagToken,
            VeranstaltungDruckVorlage,
            Mannschaftsmitglied,
            Mannschaft,
            Wettkampftag,
            Veranstaltung,
            LigaDatei,
            Liga,
            VereinsEinladung,
            Vereinsmitglied,
            Verein,
            Region,
            Nachricht,
        ):
            model.objects.all().delete()

    # ── Aufbau ───────────────────────────────────────────────────────────────

    def _baue_wettkampfzustand(self, uebung: int, sportjahr: int, vorjahr: bool = False):
        liga = Liga.objects.get(name='Trainingsliga Recurve')
        disziplin = Disziplin.objects.get(name='Recurve')
        vereine = list(Verein.objects.order_by('identifier')[:LIGA_GROESSE])
        heute = date.today()

        laufend = uebung >= LAUFEND_AB
        va = Veranstaltung.objects.create(
            name=f'Trainingsliga Recurve {sportjahr}',
            sportjahr=sportjahr,
            liga=liga,
            meldedeadline=heute - timedelta(days=7),
            groesse=LIGA_GROESSE,
            phase=Veranstaltung.Phase.LAUFEND if laufend else Veranstaltung.Phase.GEPLANT,
        )

        # Tag 1 = heute (Zeitfenster des Ausrichters), Tag 2 zwei Wochen später.
        # Ausrichter: Verein 1 (dort sind training_sportleiter/-ausrichter zugeordnet) bzw. Verein 2.
        wettkampftage = []
        for tag, (delta_tage, verein) in enumerate(((0, vereine[0]), (14, vereine[1])), start=1):
            wettkampftage.append(Wettkampftag.objects.create(
                veranstaltung=va,
                tag=tag,
                datum=heute + timedelta(days=delta_tage),
                strasse=f'Schützenstraße {tag}',
                plz='12345',
                ortsname=verein.name,
                beginn='10:00',
                ausrichter=verein,
            ))

        if vorjahr:
            # Übung 4b: aktuelle Veranstaltung bleibt leer, Vorjahr + Nachbarligen werden aufgebaut
            self._baue_vorjahr(liga, disziplin, sportjahr)
            return

        mannschaften = self._baue_mannschaften(
            va if uebung >= ZUGEORDNET_AB else None,
            vereine, disziplin, sportjahr, uebung,
        )

        if laufend:
            self._baue_spielplan(wettkampftage[0], mannschaften)
            runden = RUNDEN_FERTIG.get(uebung, 0)
            if runden:
                self._baue_ergebnisse(wettkampftage[0], runden)

    def _baue_vorjahr(self, liga: Liga, disziplin: Disziplin, sportjahr: int):
        """Übung 4b: Liga darüber und Liga darunter anlegen und für alle drei Ligen eine
        abgeschlossene Vorjahressaison (Kader, Spielplan, Ergebnisse, Tabelle) aufbauen."""
        ligaleiter = get_user_model().objects.get(username='training_ligaleiter')
        region = liga.region

        oberliga = Liga.objects.create(
            name=OBERLIGA_NAME, region=region, disziplin=disziplin, verantwortlicher=ligaleiter,
            beschreibung='Automatisch angelegte Liga über der Trainingsliga (Schulung).',
        )
        unterliga = Liga.objects.create(
            name=UNTERLIGA_NAME, region=region, disziplin=disziplin, verantwortlicher=ligaleiter,
            uebergeordnete_liga=liga,
            beschreibung='Automatisch angelegte Liga unter der Trainingsliga (Schulung).',
        )
        liga.uebergeordnete_liga = oberliga
        liga.save(update_fields=['uebergeordnete_liga'])

        self._lege_neue_vereine_an(region)
        for ziel_liga, kennungen in (
            (oberliga, OBERLIGA_VEREINE),
            (liga, EIGENE_LIGA_VEREINE),
            (unterliga, UNTERLIGA_VEREINE),
        ):
            vereine = [Verein.objects.get(identifier=k) for k in kennungen]
            self._baue_abgeschlossene_saison(ziel_liga, disziplin, sportjahr - 1, vereine)

    def _lege_neue_vereine_an(self, region: Region):
        """Fünf zusätzliche Vereine à 5 Schützen (Namensschema wie in `seed_training`)."""
        for kennung, name in NEUE_VEREINE.items():
            i = int(kennung[-3:]) - 1
            verein = Verein.objects.create(identifier=kennung, name=name, region=region)
            for j in range(5):
                Vereinsmitglied.objects.create(
                    mitgliedsnummer=f'{kennung}-{j + 1:02d}',
                    vorname=VORNAMEN[(i * 5 + j) % len(VORNAMEN)],
                    nachname=NACHNAMEN[(i * 7 + j * 3) % len(NACHNAMEN)],
                    geburtsjahr=1985,
                    nationalitaet='DE',
                    verein=verein,
                    beitrittsdatum=date(2020, 1, 1),
                )

    def _baue_abgeschlossene_saison(self, liga: Liga, disziplin: Disziplin, sportjahr: int, vereine: list[Verein]):
        va = Veranstaltung.objects.create(
            name=f'{liga.name} {sportjahr}',
            sportjahr=sportjahr,
            liga=liga,
            meldedeadline=date(sportjahr, 9, 1),
            groesse=LIGA_GROESSE,
            phase=Veranstaltung.Phase.ABGESCHLOSSEN,
        )
        wtag = Wettkampftag.objects.create(
            veranstaltung=va, tag=1, datum=date.today() - timedelta(days=365),
            strasse='Schützenstraße 1', plz='12345', ortsname=vereine[0].name,
            beginn='10:00', ausrichter=vereine[0],
        )
        mannschaften = []
        for i, verein in enumerate(vereine):
            m = Mannschaft.objects.create(
                verein=verein, sportjahr=sportjahr, nummer=1, veranstaltung=va,
                disziplin=disziplin, startposition=i + 1,
            )
            kader = list(Vereinsmitglied.objects.filter(verein=verein).order_by('mitgliedsnummer'))
            for j, vm in enumerate(kader[:KADER_GROESSE[i]], start=1):
                Mannschaftsmitglied.objects.create(mannschaft=m, vereinsmitglied=vm, rueckennummer=j)
            mannschaften.append(m)
        self._baue_spielplan(wtag, mannschaften)
        self._baue_ergebnisse(wtag, 6)

    def _baue_mannschaften(self, va, vereine, disziplin, sportjahr, uebung) -> list[Mannschaft]:
        """4 Mannschaften (Verein 1–4). Vor Übung 4 gibt es keine; in Übung 4 fehlt Verein 1
        (die melden die Teilnehmer selbst), und alle liegen im Pool (`va` ist dann None)."""
        mannschaften = []
        for i, verein in enumerate(vereine):
            if uebung == POOL_AB and i == 0:
                continue
            m = Mannschaft.objects.create(
                verein=verein,
                sportjahr=sportjahr,
                nummer=1,
                veranstaltung=va,
                disziplin=disziplin,
                startposition=(i + 1) if uebung >= LAUFEND_AB else None,
            )
            kader = list(Vereinsmitglied.objects.filter(verein=verein).order_by('mitgliedsnummer'))
            for j, vm in enumerate(kader[:KADER_GROESSE[i]], start=1):
                Mannschaftsmitglied.objects.create(mannschaft=m, vereinsmitglied=vm, rueckennummer=j)
            mannschaften.append(m)
        return mannschaften

    def _baue_spielplan(self, wtag: Wettkampftag, mannschaften: list[Mannschaft]):
        """Wie `SpielplanController._create_satzsystem_spielplan` — Rang = Startposition."""
        ranked = sorted(mannschaften, key=lambda m: m.startposition or 999)
        for nr, begegnung, home_pos, away_pos in _SPIELPLAENE[LIGA_GROESSE]:
            scheibe_home = (begegnung - 1) * 2 + 1
            Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=ranked[home_pos - 1], scheibennummer=scheibe_home,
            )
            Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=ranked[away_pos - 1], scheibennummer=scheibe_home + 1,
            )

    def _baue_ergebnisse(self, wtag: Wettkampftag, runden: int):
        """Schreibt die deterministischen Ergebnisse der Runden 1..`runden` (siehe `_training_daten`)."""
        paare: dict[tuple[int, int], list[Match]] = defaultdict(list)
        for m in Match.objects.filter(wettkampftag=wtag, nr__lte=runden).select_related('mannschaft'):
            paare[(m.nr, m.begegnung)].append(m)

        for (nr, begegnung), paar in sorted(paare.items()):
            home = next(m for m in paar if m.scheibennummer % 2 == 1)
            away = next(m for m in paar if m.scheibennummer % 2 == 0)
            daten = begegnung_saetze(nr, begegnung)

            for seite, match in (('home', home), ('away', away)):
                schuetzen = list(
                    Mannschaftsmitglied.objects.filter(mannschaft=match.mannschaft)
                    .order_by('rueckennummer')[:3]
                )
                for satz_nr, satz in enumerate(daten['saetze'], start=1):
                    for mm, (p1, p2) in zip(schuetzen, satz[seite]):
                        Passe.objects.create(
                            match=match, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                            ringzahl_pfeil1=p1, ringzahl_pfeil2=p2,
                        )
                for satz_nr, punkte in enumerate(daten['strafpunkte'][seite], start=1):
                    setattr(match, f'strafpunkte_satz{satz_nr}', punkte)
                match.save(update_fields=[f'strafpunkte_satz{i}' for i in range(1, 6)])

            _calc_und_speichere_punkte(home, away)
