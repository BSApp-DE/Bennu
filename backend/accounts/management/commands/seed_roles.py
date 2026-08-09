"""
Management-Command: python manage.py seed_roles

Legt die Standard-Rollen (Django Groups) mit ihren Rechten an oder aktualisiert sie.
Idempotent: kann beliebig oft ausgeführt werden.

Wenn neue Permissions (durch neue Modelle) hinzukommen, einfach die jeweiligen
Listen unten erweitern und seed_roles erneut ausführen.
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

# ── Rollendefinition ──────────────────────────────────────────────────────────
#
# Format: 'app_label.codename'
# Verfügbare Aktionen: view, add, change, delete
#
# Hinweis: Die Admin-Rolle erhält alle Rechte automatisch via Permission.objects.all().
# Zusätzlich muss is_staff=True am User-Objekt gesetzt sein, damit Staff-only-
# Endpoints (z. B. Einstellungen) zugänglich sind.

ROLES: dict[str, list[str] | str] = {

    # ── Sportleiter ───────────────────────────────────────────────────────────
    # Verwaltet einen Verein: Mitglieder, Mannschaften, Anmeldungen.
    # Kann Ligen und Veranstaltungen lesen (zum Anmelden), aber nicht bearbeiten.
    'Sportleiter': [
        # Eigenen Verein lesen und bearbeiten (kein Anlegen/Löschen — bleibt beim Admin)
        'vereinsverwaltung.manage_own_verein',
        'vereinsverwaltung.view_verein',
        'vereinsverwaltung.change_verein',
        # Vereinsmitglieder vollständig verwalten
        'vereinsverwaltung.view_vereinsmitglied',
        'vereinsverwaltung.add_vereinsmitglied',
        'vereinsverwaltung.change_vereinsmitglied',
        'vereinsverwaltung.delete_vereinsmitglied',
        # Wettkampfstruktur lesen (nur Ansicht)
        'wettkampf.view_disziplin',
        'wettkampf.view_liga',
        'wettkampf.view_veranstaltung',
        'wettkampf.view_wettkampftag',
        # Mannschaften und Aufstellungen vollständig verwalten
        'wettkampf.view_mannschaft',
        'wettkampf.add_mannschaft',
        'wettkampf.change_mannschaft',
        'wettkampf.delete_mannschaft',
        'wettkampf.view_mannschaftsmitglied',
        'wettkampf.add_mannschaftsmitglied',
        'wettkampf.change_mannschaftsmitglied',
        'wettkampf.delete_mannschaftsmitglied',
        # Druckvorlagen nur lesen (auswählen/drucken, z.B. Lizenzen, Rückennummern),
        # nicht verwalten (Issue #94)
        'wettkampf.view_druckvorlage',
    ],

    # ── Ligaleiter ────────────────────────────────────────────────────────────
    # Verwaltet eine oder mehrere Ligen in seiner Region: Vereine, Mitglieder,
    # Mannschaften, Veranstaltungen, Wettkampftage, Phasenwechsel, Durchführung.
    # Alle schreibenden Zugriffe sind im Backend auf seine Region(en) beschränkt.
    # Co-Ligaleiter (Liga.co_verantwortliche, Issue #7) reiten auf derselben Gruppe/
    # denselben Permissions — kein eigenes Permission-Codename nötig, das Scoping
    # (welche konkrete(n) Liga(en)) läuft über vereinsverwaltung.utils.verwaltete_liga_ids().
    'Ligaleiter': [
        # Vereine in seiner Region vollständig verwalten (Anlegen/Bearbeiten, kein Löschen)
        'vereinsverwaltung.view_verein',
        'vereinsverwaltung.add_verein',
        'vereinsverwaltung.change_verein',
        # Vereinsmitglieder in seiner Region vollständig verwalten
        'vereinsverwaltung.view_vereinsmitglied',
        'vereinsverwaltung.add_vereinsmitglied',
        'vereinsverwaltung.change_vereinsmitglied',
        'vereinsverwaltung.delete_vereinsmitglied',
        # Disziplinen lesen
        'wettkampf.view_disziplin',
        # Ligen vollständig verwalten
        'wettkampf.view_liga',
        'wettkampf.add_liga',
        'wettkampf.change_liga',
        'wettkampf.delete_liga',
        # Veranstaltungen vollständig verwalten
        'wettkampf.view_veranstaltung',
        'wettkampf.add_veranstaltung',
        'wettkampf.change_veranstaltung',
        'wettkampf.delete_veranstaltung',
        # Wettkampftage vollständig verwalten
        'wettkampf.view_wettkampftag',
        'wettkampf.add_wettkampftag',
        'wettkampf.change_wettkampftag',
        'wettkampf.delete_wettkampftag',
        # Mannschaften in seiner Region vollständig verwalten
        'wettkampf.view_mannschaft',
        'wettkampf.add_mannschaft',
        'wettkampf.change_mannschaft',
        'wettkampf.delete_mannschaft',
        # Mannschaftsmitglieder verwalten (Startaufstellung, Nachmeldungen)
        'wettkampf.view_mannschaftsmitglied',
        'wettkampf.add_mannschaftsmitglied',
        'wettkampf.change_mannschaftsmitglied',
        'wettkampf.delete_mannschaftsmitglied',
        # Spielplan und Ergebnisse verwalten
        'wettkampf.view_match',
        'wettkampf.add_match',
        'wettkampf.change_match',
        'wettkampf.delete_match',
        'wettkampf.view_passe',
        'wettkampf.add_passe',
        'wettkampf.change_passe',
        'wettkampf.delete_passe',
        # Druckvorlagen vollständig verwalten (Erstellen, Bearbeiten, Löschen)
        'wettkampf.view_druckvorlage',
        'wettkampf.add_druckvorlage',
        'wettkampf.change_druckvorlage',
        'wettkampf.delete_druckvorlage',
    ],

    # ── Ausrichter ────────────────────────────────────────────────────────────
    # Verantwortlich für die Trefferaufnahme an einem Wettkampftag.
    # Darf Nachmeldungen durchführen: neue Vereinsmitglieder anlegen und
    # Schützen einer Mannschaft hinzufügen.
    'Ausrichter': [
        # Semantische Rolle: Wettkampftag-Durchführung
        'wettkampf.run_wettkampftag',
        # Wettkampfdaten lesen
        'vereinsverwaltung.view_verein',
        'vereinsverwaltung.view_vereinsmitglied',
        'vereinsverwaltung.add_vereinsmitglied',
        'wettkampf.view_disziplin',
        'wettkampf.view_liga',
        'wettkampf.view_veranstaltung',
        'wettkampf.view_wettkampftag',
        'wettkampf.view_mannschaft',
        'wettkampf.view_mannschaftsmitglied',
        'wettkampf.add_mannschaftsmitglied',
        'wettkampf.change_mannschaftsmitglied',
        # Ergebnisse erfassen und lesen
        'wettkampf.view_match',
        'wettkampf.change_match',
        'wettkampf.view_passe',
        'wettkampf.add_passe',
        'wettkampf.change_passe',
        # Druckvorlagen nur lesen (auswählen/drucken), nicht verwalten
        'wettkampf.view_druckvorlage',
    ],

    # ── Admin ─────────────────────────────────────────────────────────────────
    # Darf alles. Erhält alle vorhandenen Permissions.
    # Zusätzlich muss is_staff=True am User-Objekt gesetzt sein.
    'Admin': '__all__',
}


class Command(BaseCommand):
    help = 'Legt Standard-Rollen mit Rechten an oder aktualisiert sie (idempotent).'

    def handle(self, *args, **kwargs):
        self.stdout.write('Seede Rollen…')

        for role_name, perms in ROLES.items():
            group, created = Group.objects.get_or_create(name=role_name)

            if perms == '__all__':
                group.permissions.set(Permission.objects.all())
            else:
                perm_objects = []
                for perm_str in perms:
                    app_label, codename = perm_str.split('.')
                    try:
                        perm = Permission.objects.get(
                            content_type__app_label=app_label,
                            codename=codename,
                        )
                        perm_objects.append(perm)
                    except Permission.DoesNotExist:
                        self.stderr.write(
                            self.style.WARNING(f'  Permission nicht gefunden: {perm_str}')
                        )
                group.permissions.set(perm_objects)

            count = group.permissions.count()
            label = 'angelegt' if created else 'aktualisiert'
            self.stdout.write(
                self.style.SUCCESS(f'  ✓ {role_name} {label} ({count} Rechte)')
            )

        self.stdout.write(self.style.SUCCESS('Rollen erfolgreich geseeded.'))
