"""
Management-Command: python manage.py seed_testdata

Legt Testdaten an:
  - 1 Region (Test)
  - 8 Vereine mit je 5 Vereinsmitgliedern
  - 1 Disziplin (Recurve)
  - 1 Liga (Testliga Recurve, Größe 8)
  - 1 Veranstaltung in Phase Laufend mit 4 Wettkampftagen
  - 8 Mannschaften (je eine pro Verein), in der Veranstaltung eingeschrieben
  - Je 5 Mannschaftsmitglieder pro Mannschaft

Idempotent: bestehende Objekte werden anhand von Bezeichnern gefunden,
nur fehlende Objekte werden angelegt.
"""

import random
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from vereinsverwaltung.models import Region, Verein, Vereinsmitglied
from wettkampf.models import (
    Disziplin,
    Liga,
    Mannschaft,
    Mannschaftsmitglied,
    Veranstaltung,
    Wettkampftag,
)

User = get_user_model()

VEREIN_NAMEN = [
    "SV Adler Testheim",
    "BSC Blauer Pfeil",
    "Schützenverein Eichwald",
    "SC Goldener Bogen",
    "TSV Haselbach",
    "ASV Münzenberg",
    "SV Schwarzwald-Bogner",
    "Bogensportclub Weißtal",
]

VORNAMEN = [
    "Anna", "Bernd", "Clara", "Dieter", "Eva",
    "Frank", "Greta", "Hans", "Ines", "Jonas",
    "Karin", "Lars", "Maria", "Norbert", "Olga",
    "Peter", "Quynh", "Rosa", "Stefan", "Tanja",
    "Uwe", "Vera", "Walter", "Xenia", "Yannick",
    "Zoe", "Andreas", "Birgit", "Christian", "Dagmar",
    "Erik", "Franziska", "Georg", "Hanna", "Igor",
    "Jana", "Klaus", "Lena", "Michael", "Nina",
]

NACHNAMEN = [
    "Müller", "Schmidt", "Schneider", "Fischer", "Weber",
    "Meyer", "Wagner", "Becker", "Schulz", "Hoffmann",
    "Koch", "Bauer", "Richter", "Klein", "Wolf",
    "Schröder", "Neumann", "Schwarz", "Zimmermann", "Braun",
    "Krüger", "Hartmann", "Lange", "Werner", "Schmitt",
    "Krause", "Meier", "Lehmann", "Köhler", "Schulze",
    "Walter", "Mayer", "Huber", "Kaiser", "Fuchs",
    "Peters", "Lang", "Scholz", "Möller", "Weiß",
]


class Command(BaseCommand):
    help = "Legt Testdaten für die Wettkampfdurchführung an (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sportjahr",
            type=int,
            default=2025,
            help="Sportjahr der Testveranstaltung (default: 2025)",
        )
        parser.add_argument(
            "--admin-username",
            default="admin",
            help="Benutzername des Admin-Users als Ligaleiter (default: admin)",
        )

    def handle(self, *args, **options):
        sportjahr = options["sportjahr"]
        admin_username = options["admin_username"]
        rng = random.Random(42)  # deterministisch für Reproduzierbarkeit

        self.stdout.write("Lege Testdaten an…")

        # ── 1. Region ────────────────────────────────────────────────────────
        region, created = Region.objects.get_or_create(
            region_kuerzel="TEST",
            defaults={
                "region_name": "Testregion",
                "region_typ": "Landesverband",
            },
        )
        self._log(created, "Region", region.region_name)

        # ── 2. Ligaleiter (Admin-User) ────────────────────────────────────────
        try:
            ligaleiter = User.objects.get(username=admin_username)
        except User.DoesNotExist:
            ligaleiter = User.objects.create_superuser(
                username=admin_username,
                email=f"{admin_username}@test.local",
                password="admin",
            )
            self.stdout.write(
                self.style.WARNING(
                    f"  ⚠ User '{admin_username}' nicht gefunden → als Superuser angelegt (Passwort: admin)"
                )
            )

        # ── 3. Disziplin ─────────────────────────────────────────────────────
        disziplin, created = Disziplin.objects.get_or_create(name="Recurve")
        self._log(created, "Disziplin", disziplin.name)

        # ── 4. Liga ──────────────────────────────────────────────────────────
        liga, created = Liga.objects.get_or_create(
            name="Testliga Recurve",
            defaults={
                "region": region,
                "disziplin": disziplin,
                "verantwortlicher": ligaleiter,
                "beschreibung": "Automatisch angelegte Testliga",
            },
        )
        self._log(created, "Liga", liga.name)

        # ── 5. Vereine & Vereinsmitglieder ────────────────────────────────────
        vereine = []
        for i, vereinsname in enumerate(VEREIN_NAMEN):
            identifier = f"TEST{i+1:03d}"
            verein, created = Verein.objects.get_or_create(
                identifier=identifier,
                defaults={"name": vereinsname, "region": region},
            )
            self._log(created, "Verein", verein.name)

            # 5 Vereinsmitglieder pro Verein
            mitglieder = []
            for j in range(5):
                mitgliedsnummer = f"TEST{i+1:03d}-{j+1:02d}"
                vorname = VORNAMEN[(i * 5 + j) % len(VORNAMEN)]
                nachname = NACHNAMEN[(i * 7 + j * 3) % len(NACHNAMEN)]
                geburtsdatum = date(
                    1970 + rng.randint(0, 40),
                    rng.randint(1, 12),
                    rng.randint(1, 28),
                )
                vm, created = Vereinsmitglied.objects.get_or_create(
                    mitgliedsnummer=mitgliedsnummer,
                    defaults={
                        "vorname": vorname,
                        "nachname": nachname,
                        "geburtsdatum": geburtsdatum,
                        "nationalitaet": "DE",
                        "verein": verein,
                        "beitrittsdatum": date(2020, 1, 1),
                    },
                )
                mitglieder.append(vm)
                self._log(created, "  Vereinsmitglied", f"{vm.vorname} {vm.nachname}")

            vereine.append((verein, mitglieder))

        # ── 6. Veranstaltung ──────────────────────────────────────────────────
        veranstaltung, created = Veranstaltung.objects.get_or_create(
            liga=liga,
            sportjahr=sportjahr,
            defaults={
                "name": f"Testliga Recurve {sportjahr}",
                "ligaleiter": ligaleiter,
                "meldedeadline": date(sportjahr, 3, 1),
                "groesse": 8,
                "phase": Veranstaltung.Phase.LAUFEND,
            },
        )
        self._log(created, "Veranstaltung", veranstaltung.name)

        # Phase auf Laufend setzen falls sie noch Geplant ist
        if veranstaltung.phase == Veranstaltung.Phase.GEPLANT:
            veranstaltung.phase = Veranstaltung.Phase.LAUFEND
            veranstaltung.save(update_fields=["phase"])
            self.stdout.write("  → Phase auf Laufend gesetzt")

        # ── 7. Wettkampftage ──────────────────────────────────────────────────
        start_datum = date(sportjahr, 4, 6)
        for tag_nr in range(1, 5):
            tag_datum = start_datum + timedelta(weeks=(tag_nr - 1) * 6)
            ausrichter = vereine[(tag_nr - 1) % len(vereine)][0]
            wtag, created = Wettkampftag.objects.get_or_create(
                veranstaltung=veranstaltung,
                tag=tag_nr,
                defaults={
                    "datum": tag_datum,
                    "ortsname": ausrichter.name,
                    "strasse": f"Schützenstraße {tag_nr}",
                    "plz": f"1234{tag_nr}",
                    "beginn": "10:00",
                    "ausrichter": ausrichter,
                },
            )
            self._log(created, "Wettkampftag", f"Tag {wtag.tag} ({wtag.datum})")

        # ── 8. Mannschaften einschreiben ──────────────────────────────────────
        for i, (verein, mitglieder) in enumerate(vereine):
            # Mannschaft im Pool anlegen falls nicht vorhanden
            mannschaft, created = Mannschaft.objects.get_or_create(
                verein=verein,
                sportjahr=sportjahr,
                veranstaltung=veranstaltung,
                defaults={"nummer": i + 1, "startposition": i + 1},
            )
            if created:
                self._log(True, "Mannschaft", f"{verein.name}")
            else:
                self._log(False, "Mannschaft", f"{verein.name}")

            # Startposition setzen
            if mannschaft.startposition is None:
                mannschaft.startposition = i + 1
                mannschaft.save(update_fields=["startposition"])

            # Mannschaftsmitglieder
            for j, vm in enumerate(mitglieder):
                mm, created = Mannschaftsmitglied.objects.get_or_create(
                    mannschaft=mannschaft,
                    vereinsmitglied=vm,
                    defaults={"rueckennummer": j + 1},
                )
                self._log(created, "    Mitglied", f"{vm.vorname} {vm.nachname} (#{j+1})")

        self.stdout.write(self.style.SUCCESS("\n✓ Testdaten erfolgreich angelegt."))
        self.stdout.write(
            f"\n  Veranstaltung: {veranstaltung.name} (ID {veranstaltung.id})"
        )
        self.stdout.write(f"  Phase: Laufend — der 'Durchführen'-Button ist sichtbar")
        self.stdout.write(
            f"  URL:  /verwaltung/veranstaltungen/{veranstaltung.id}"
        )

    def _log(self, created: bool, typ: str, name: str):
        if created:
            self.stdout.write(self.style.SUCCESS(f"  + {typ}: {name}"))
        else:
            self.stdout.write(f"    {typ}: {name} (bereits vorhanden)")
