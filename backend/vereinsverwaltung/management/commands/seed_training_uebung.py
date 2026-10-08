"""
Management-Command: python manage.py seed_training_uebung <1-8>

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
    WettkampftagToken,
)
from ._training_daten import begegnung_saetze

UEBUNGEN = range(1, 9)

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


class Command(BaseCommand):
    help = 'Setzt die Trainingsinstanz zurück und stellt den Ausgangszustand für eine Übung her.'

    def add_arguments(self, parser):
        parser.add_argument('uebung', type=int, choices=list(UEBUNGEN), help='Übungsnummer 1–8')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'seed_training_uebung darf nur im DEBUG-Modus ausgeführt werden (DEBUG=True).'
            )
        uebung = options['uebung']

        with transaction.atomic():
            self._wipe()
            # seed_training prüft TRAINING_PASSWORD selbst; seine Ausgabe unterdrücken wir.
            call_command('seed_training', stdout=StringIO())
            sportjahr = date.today().year
            AppSetting.set('aktuelles_sportjahr', str(sportjahr))
            if uebung >= POOL_AB:
                self._baue_wettkampfzustand(uebung, sportjahr)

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

    def _baue_wettkampfzustand(self, uebung: int, sportjahr: int):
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

        mannschaften = self._baue_mannschaften(
            va if uebung >= ZUGEORDNET_AB else None,
            vereine, disziplin, sportjahr, uebung,
        )

        if laufend:
            self._baue_spielplan(wettkampftage[0], mannschaften)
            runden = RUNDEN_FERTIG.get(uebung, 0)
            if runden:
                self._baue_ergebnisse(wettkampftage[0], runden)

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
