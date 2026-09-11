"""
Management-Command: python manage.py seed_training

Legt Grunddaten für eine temporäre Trainings-/Schulungsinstanz an (Issue #57):
  - 1 Region (Trainingsregion)
  - 1 Disziplin (Recurve, falls noch nicht vorhanden)
  - 1 Liga darin
  - 7 Vereine mit je 5 Vereinsmitgliedern (Schützen) — bewusst OHNE Veranstaltung/
    Mannschaft/Match: das übt der Trainer/die Trainees live während der Schulung.
  - 3 Demo-User (je einer für Ligaleiter/Sportleiter/Ausrichter), bewusst OHNE
    E-Mail-Adresse und OHNE TOTP — analog zu `seed_e2e_user.py`s `e2e_user`: eine
    gesetzte E-Mail würde automatisch den Mail-OTP-MFA-Schritt auslösen
    (accounts/api.py:login — `if user.email: ...`), das würde hier den reibungslosen
    Schulungsablauf stören.
  - Ein Hinweis-Widget mit dem Instanznamen auf der Startseite (HomepageConfig.widgets,
    gerendert von WidgetTextBlock.svelte) — kein eigener API-Endpoint nötig.

Guard: läuft nur mit DEBUG=True (wie seed_testdata.py/seed_e2e_user.py) — eine
Trainingsinstanz läuft laut Ticket-Vorgabe bewusst mit DEBUG=True, da sie ohnehin
nur temporär und ohne echte Nutzerdaten existiert.

Passwort der 3 Demo-User kommt ausschließlich aus der Pflicht-Env-Var TRAINING_PASSWORD
— kein Fallback im Code (siehe CLAUDE.md „Keine Secrets im Code"), der reale Wert lebt
nur in .env/.env.example.

Idempotent: bestehende Objekte werden anhand von Bezeichnern gefunden, nur fehlende
Objekte werden angelegt. Erneutes Ausführen dupliziert weder Daten noch das
Homepage-Widget.
"""

import os
from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from homepage.models import HomepageConfig
from wettkampf.models import Disziplin, Liga
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied

User = get_user_model()

REGION_KUERZEL = 'TRAIN'
LIGA_NAME = 'Trainingsliga Recurve'

VEREIN_NAMEN = [
    'SV Trainingsheim',
    'BSC Übungsplatz',
    'Schützenverein Lehrgang',
    'SC Demobogen',
    'TSV Schulungsfeld',
    'ASV Probelauf',
    'Bogensportclub Musterstadt',
]

VORNAMEN = [
    'Anna', 'Bernd', 'Clara', 'Dieter', 'Eva',
    'Frank', 'Greta', 'Hans', 'Ines', 'Jonas',
    'Karin', 'Lars', 'Maria', 'Norbert', 'Olga',
    'Peter', 'Quynh', 'Rosa', 'Stefan', 'Tanja',
    'Uwe', 'Vera', 'Walter', 'Xenia', 'Yannick',
    'Zoe', 'Andreas', 'Birgit', 'Christian', 'Dagmar',
    'Erik', 'Franziska', 'Georg', 'Hanna', 'Igor',
]

NACHNAMEN = [
    'Müller', 'Schmidt', 'Schneider', 'Fischer', 'Weber',
    'Meyer', 'Wagner', 'Becker', 'Schulz', 'Hoffmann',
    'Koch', 'Bauer', 'Richter', 'Klein', 'Wolf',
    'Schröder', 'Neumann', 'Schwarz', 'Zimmermann', 'Braun',
    'Krüger', 'Hartmann', 'Lange', 'Werner', 'Schmitt',
    'Krause', 'Meier', 'Lehmann', 'Köhler', 'Schulze',
    'Walter', 'Mayer', 'Huber', 'Kaiser', 'Fuchs',
]

# Marker-Feld im Widget-JSON, um das Trainings-Widget bei erneutem Lauf
# wiederzufinden (und zu ersetzen statt zu duplizieren) statt es über den
# Content-Text zu erkennen.
HOMEPAGE_WIDGET_MARKER = 'seed_training'


class Command(BaseCommand):
    help = 'Legt Grunddaten für eine temporäre Trainings-/Schulungsinstanz an (idempotent).'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'seed_training darf nur im DEBUG-Modus ausgeführt werden (DEBUG=True).'
            )
        training_password = os.getenv('TRAINING_PASSWORD')
        if not training_password:
            raise CommandError(
                'TRAINING_PASSWORD muss gesetzt sein — kein Fallback-Passwort im Code.'
            )

        self.stdout.write('Lege Trainingsdaten an…\n')

        region = self._seed_region()
        disziplin = self._seed_disziplin()
        liga = self._seed_liga(region, disziplin)
        vereine = self._seed_vereine(region)
        self._seed_demo_user(liga, vereine, training_password)
        self._seed_homepage_hinweis()

        self.stdout.write(self.style.SUCCESS('\n✓ Trainingsdaten erfolgreich angelegt.'))

    # ── Grunddaten ───────────────────────────────────────────────────────────

    def _seed_region(self) -> Region:
        region, created = Region.objects.get_or_create(
            region_kuerzel=REGION_KUERZEL,
            defaults={'region_name': 'Trainingsregion', 'region_typ': 'Landesverband'},
        )
        self._log(created, 'Region', region.region_name)
        return region

    def _seed_disziplin(self) -> Disziplin:
        disziplin, created = Disziplin.objects.get_or_create(name='Recurve')
        self._log(created, 'Disziplin', disziplin.name)
        return disziplin

    def _seed_liga(self, region: Region, disziplin: Disziplin) -> Liga:
        liga, created = Liga.objects.get_or_create(
            name=LIGA_NAME,
            defaults={
                'region': region,
                'disziplin': disziplin,
                'beschreibung': 'Automatisch angelegte Liga für Schulungszwecke.',
            },
        )
        self._log(created, 'Liga', liga.name)
        return liga

    def _seed_vereine(self, region: Region) -> list[Verein]:
        vereine = []
        for i, vereinsname in enumerate(VEREIN_NAMEN):
            identifier = f'TRAIN{i + 1:03d}'
            verein, created = Verein.objects.get_or_create(
                identifier=identifier,
                defaults={'name': vereinsname, 'region': region},
            )
            self._log(created, 'Verein', verein.name)

            for j in range(5):
                mitgliedsnummer = f'TRAIN{i + 1:03d}-{j + 1:02d}'
                vorname = VORNAMEN[(i * 5 + j) % len(VORNAMEN)]
                nachname = NACHNAMEN[(i * 7 + j * 3) % len(NACHNAMEN)]
                vm, created = Vereinsmitglied.objects.get_or_create(
                    mitgliedsnummer=mitgliedsnummer,
                    defaults={
                        'vorname': vorname,
                        'nachname': nachname,
                        'geburtsdatum': date(1985, 1, 1),
                        'nationalitaet': 'DE',
                        'verein': verein,
                        'beitrittsdatum': date(2020, 1, 1),
                    },
                )
                self._log(created, '  Vereinsmitglied', f'{vm.vorname} {vm.nachname}')

            vereine.append(verein)
        return vereine

    # ── Demo-User ────────────────────────────────────────────────────────────

    def _seed_demo_user(self, liga: Liga, vereine: list[Verein], password: str) -> None:
        erster_verein = vereine[0]

        ligaleiter = self._get_or_create_user('training_ligaleiter', password, 'Ligaleiter')
        if liga.verantwortlicher_id != ligaleiter.id:
            liga.verantwortlicher = ligaleiter
            liga.save(update_fields=['verantwortlicher'])
            self.stdout.write(f'  → Liga "{liga.name}": verantwortlicher = {ligaleiter.username}')

        sportleiter = self._get_or_create_user('training_sportleiter', password, 'Sportleiter')
        if not erster_verein.mitarbeiter.filter(pk=sportleiter.pk).exists():
            erster_verein.mitarbeiter.add(sportleiter)
            self.stdout.write(f'  → Verein "{erster_verein.name}": + {sportleiter.username}')

        ausrichter = self._get_or_create_user('training_ausrichter', password, 'Ausrichter')
        if not erster_verein.mitarbeiter.filter(pk=ausrichter.pk).exists():
            erster_verein.mitarbeiter.add(ausrichter)
            self.stdout.write(f'  → Verein "{erster_verein.name}": + {ausrichter.username}')

    def _get_or_create_user(self, username: str, password: str, gruppenname: str):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'email': ''},
        )
        if created:
            user.set_password(password)
            user.save(update_fields=['password'])
            self.stdout.write(self.style.SUCCESS(f'  + Demo-User "{username}" angelegt.'))
        else:
            # Passwort bei jedem Lauf synchronisieren, falls TRAINING_PASSWORD sich
            # zwischen zwei Seed-Läufen geändert hat (bei jedem `docker compose up`
            # neu gesetzt, kein manuelles Nachpflegen gewünscht).
            user.set_password(password)
            user.save(update_fields=['password'])
            self.stdout.write(f'    Demo-User "{username}" bereits vorhanden (Passwort aktualisiert).')

        try:
            gruppe = Group.objects.get(name=gruppenname)
        except Group.DoesNotExist:
            raise CommandError(
                f'Gruppe "{gruppenname}" existiert nicht — `seed_roles` muss vor '
                f'`seed_training` laufen (entrypoint.sh macht das automatisch).'
            )
        if not user.groups.filter(pk=gruppe.pk).exists():
            user.groups.add(gruppe)
            self.stdout.write(f'    + Gruppe "{gruppenname}" zugewiesen.')

        return user

    # ── Homepage-Hinweis ─────────────────────────────────────────────────────

    def _seed_homepage_hinweis(self) -> None:
        name = os.getenv('TRAINING_INSTANCE_NAME', 'Trainingsinstanz')
        widget = {
            'type': 'text_block',
            'title': f'🎓 {name}',
            'content': (
                f'<p>Das hier ist die Trainingsinstanz <strong>{name}</strong> — '
                f'alle Daten sind Übungsdaten, nichts hiervon ist produktiv.</p>'
            ),
            '_marker': HOMEPAGE_WIDGET_MARKER,
        }

        config = HomepageConfig.get_singleton()
        widgets = list(config.widgets or [])
        bestehende = [w for w in widgets if isinstance(w, dict) and w.get('_marker') == HOMEPAGE_WIDGET_MARKER]
        andere = [w for w in widgets if not (isinstance(w, dict) and w.get('_marker') == HOMEPAGE_WIDGET_MARKER)]

        config.widgets = [widget] + andere
        config.save(update_fields=['widgets'])

        if bestehende:
            self.stdout.write(f'  → Homepage-Hinweis-Widget aktualisiert ("{name}").')
        else:
            self.stdout.write(self.style.SUCCESS(f'  + Homepage-Hinweis-Widget angelegt ("{name}").'))

    def _log(self, created: bool, typ: str, name: str):
        if created:
            self.stdout.write(self.style.SUCCESS(f'  + {typ}: {name}'))
        else:
            self.stdout.write(f'    {typ}: {name} (bereits vorhanden)')
