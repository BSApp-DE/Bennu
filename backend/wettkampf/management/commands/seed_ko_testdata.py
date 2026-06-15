"""
Management-Command: python manage.py seed_ko_testdata

Legt eine KO-Test-Liga an (für manuelle Verifikation der Schusszettel-UI
im KO-Modus, Issue #8):
  - 1 Liga im KO-System (Größe 4)
  - 1 Veranstaltung (Laufend, Sportjahr 2099)
  - 4 Mannschaften aus bestehenden Vereinen (Startaufstellung 1–4)
  - 1 Wettkampftag mit komplettem KO-Bracket (Runde 1: 2 Begegnungen,
    Runde 2: 1 Begegnung mit bracket_parent_home/away auf Runde 1)
  - Runde 1, Begegnung 1: vollständige Pässe mit 5:5-Satzgleichstand
    (ohne Vorteil) — zum Testen der Vorteil-Auswahl
  - Runde 1, Begegnung 2: keine Pässe
  - Runde 2: Mannschaften noch unbekannt (Sieger-Platzhalter)

Idempotent: bestehende Objekte werden anhand von Bezeichnern gefunden.
"""

from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from vereinsverwaltung.models import Verein, Vereinsmitglied
from wettkampf.api import _KO_SPIELPLAENE
from wettkampf.models import (
    Disziplin,
    Liga,
    Mannschaft,
    Mannschaftsmitglied,
    Match,
    Passe,
    Veranstaltung,
    Wettkampftag,
)

User = __import__('django.contrib.auth', fromlist=['get_user_model']).get_user_model()


class Command(BaseCommand):
    help = "Legt eine KO-Test-Liga mit 5:5-Satzgleichstand-Begegnung für manuelle UI-Tests an (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--admin-username",
            default="admin",
            help="Benutzername des Admin-Users als Ligaleiter (default: admin)",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Nur in DEBUG-Umgebungen ausführbar (legt Testdaten + ggf. Superuser an).")

        admin_username = options["admin_username"]

        try:
            ligaleiter = User.objects.get(username=admin_username)
        except User.DoesNotExist:
            ligaleiter = User.objects.create_superuser(
                username=admin_username,
                email=f"{admin_username}@test.local",
                password="admin",
            )
            self.stdout.write(self.style.WARNING(
                f"  ⚠ User '{admin_username}' nicht gefunden → als Superuser angelegt (Passwort: admin)"
            ))

        vereine = list(Verein.objects.all().order_by('id')[:4])
        if len(vereine) < 4:
            self.stdout.write(self.style.ERROR(
                "Mindestens 4 Vereine erforderlich. Bitte zuerst 'seed_testdata' ausführen."
            ))
            return

        disziplin = vereine[0].region.ligen.first().disziplin if vereine[0].region.ligen.exists() \
            else Disziplin.objects.first()
        if disziplin is None:
            disziplin, _ = Disziplin.objects.get_or_create(name="Recurve")

        liga, created = Liga.objects.get_or_create(
            name="KO-Test-Liga",
            defaults={
                "region": vereine[0].region,
                "disziplin": disziplin,
                "verantwortlicher": ligaleiter,
                "beschreibung": "Automatisch angelegte KO-Test-Liga",
                "modus": Liga.Modus.KOSYSTEM,
            },
        )
        if liga.modus != Liga.Modus.KOSYSTEM:
            liga.modus = Liga.Modus.KOSYSTEM
            liga.save(update_fields=["modus"])
        self._log(created, "Liga", liga.name)

        v, created = Veranstaltung.objects.get_or_create(
            liga=liga,
            sportjahr=2099,
            defaults={
                "name": "KO-Test-Cup",
                "ligaleiter": ligaleiter,
                "meldedeadline": date(2099, 1, 1),
                "groesse": 4,
                "phase": Veranstaltung.Phase.LAUFEND,
            },
        )
        if v.phase != Veranstaltung.Phase.LAUFEND:
            v.phase = Veranstaltung.Phase.LAUFEND
            v.save(update_fields=["phase"])
        self._log(created, "Veranstaltung", v.name)

        mannschaften = []
        for i, verein in enumerate(vereine, start=1):
            m, created = Mannschaft.objects.get_or_create(
                verein=verein,
                sportjahr=2099,
                veranstaltung=v,
                defaults={"nummer": i, "startposition": i},
            )
            if m.startposition != i:
                m.startposition = i
                m.save(update_fields=["startposition"])
            self._log(created, "Mannschaft", f"{verein.name} (Startposition {i})")

            mitglieder = list(Vereinsmitglied.objects.filter(verein=verein)[:3])
            for j, vm in enumerate(mitglieder, start=1):
                mm, created = Mannschaftsmitglied.objects.get_or_create(
                    mannschaft=m, vereinsmitglied=vm, defaults={"rueckennummer": j}
                )
                self._log(created, "  Mitglied", f"{vm.vorname} {vm.nachname} (#{j})")
            mannschaften.append(m)

        wtag, created = Wettkampftag.objects.get_or_create(
            veranstaltung=v, tag=1, defaults={"datum": date.today(), "beginn": "10:00"}
        )
        self._log(created, "Wettkampftag", f"Tag {wtag.tag} ({wtag.datum})")

        # ── KO-Bracket aufbauen ──────────────────────────────────────────────
        Match.objects.filter(wettkampftag=wtag).delete()

        template = _KO_SPIELPLAENE[4]
        ranked = sorted(mannschaften, key=lambda m: m.startposition or 999)
        matches_by_beg = {}
        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, *_parent in template:
            home_m = ranked[home_pos - 1] if home_pos != 0 else None
            away_m = ranked[away_pos - 1] if away_pos != 0 else None
            home_match = Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=beg, mannschaft=home_m, scheibennummer=scheibe_home
            )
            away_match = Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=beg, mannschaft=away_m, scheibennummer=scheibe_away
            )
            matches_by_beg[(nr, beg)] = (home_match, away_match)

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            if parent_nr != 0 and parent_home != 0 and parent_away != 0:
                ph = matches_by_beg.get((parent_nr, parent_home))
                pa = matches_by_beg.get((parent_nr, parent_away))
                if ph and pa:
                    for c in matches_by_beg[(nr, beg)]:
                        c.bracket_parent_home = ph[0]
                        c.bracket_parent_away = pa[0]
                        c.save(update_fields=["bracket_parent_home", "bracket_parent_away"])

        self.stdout.write(self.style.SUCCESS(f"  + KO-Bracket mit {len(matches_by_beg)} Begegnungen angelegt"))

        # ── Runde 1, Begegnung 1: 5:5-Satzgleichstand (ohne Vorteil) ──────────
        home, away = matches_by_beg[(1, 1)]
        Passe.objects.filter(match__in=[home, away]).delete()

        home_mms = list(Mannschaftsmitglied.objects.filter(mannschaft=home.mannschaft).order_by('rueckennummer')[:3])
        away_mms = list(Mannschaftsmitglied.objects.filter(mannschaft=away.mannschaft).order_by('rueckennummer')[:3])

        # Satz 1+3: Heim gewinnt (10:0), Satz 2+4: Gast gewinnt (0:10), Satz 5: unentschieden (5:5)
        heim_saetze = [(10, 10), (0, 0), (10, 10), (0, 0), (5, 5)]
        gast_saetze = [(0, 0), (10, 10), (0, 0), (10, 10), (5, 5)]

        passen = []
        for mm in home_mms:
            for satz_nr, (p1, p2) in enumerate(heim_saetze, start=1):
                passen.append(Passe(
                    match=home, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                    ringzahl_pfeil1=p1, ringzahl_pfeil2=p2,
                ))
        for mm in away_mms:
            for satz_nr, (p1, p2) in enumerate(gast_saetze, start=1):
                passen.append(Passe(
                    match=away, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                    ringzahl_pfeil1=p1, ringzahl_pfeil2=p2,
                ))
        Passe.objects.bulk_create(passen)

        home.satzpunkte = 5
        away.satzpunkte = 5
        home.matchpunkte = None
        away.matchpunkte = None
        home.vorteil_heim = None
        away.vorteil_heim = None
        home.save(update_fields=["satzpunkte", "matchpunkte", "vorteil_heim"])
        away.save(update_fields=["satzpunkte", "matchpunkte", "vorteil_heim"])

        self.stdout.write(self.style.SUCCESS(
            f"  + Runde 1, Begegnung 1: 5:5-Satzgleichstand gespeichert (Match-IDs {home.id}/{away.id})"
        ))
        self.stdout.write(self.style.SUCCESS(
            f"\n✓ KO-Testdaten angelegt. Wettkampftag-ID: {wtag.id}"
        ))
        self.stdout.write(
            f"  Schusszettel R1/Beg1 (5:5): /durchfuehrung/{wtag.id}/schusszettel/{home.id}"
        )
        r2_home, r2_away = matches_by_beg[(2, 1)]
        self.stdout.write(
            f"  Schusszettel R2/Beg1 (Sieger-Platzhalter): /durchfuehrung/{wtag.id}/schusszettel/{r2_home.id}"
        )

    def _log(self, created: bool, typ: str, name: str):
        if created:
            self.stdout.write(self.style.SUCCESS(f"  + {typ}: {name}"))
        else:
            self.stdout.write(f"    {typ}: {name} (bereits vorhanden)")
