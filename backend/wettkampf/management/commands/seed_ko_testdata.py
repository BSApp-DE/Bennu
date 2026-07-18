"""
Management-Command: python manage.py seed_ko_testdata

Legt KO-Test-Ligen an (für manuelle Verifikation der Schusszettel-UI
im KO-Modus):
  - KO-Test-Liga (Größe 4) und KO-Test-Liga-8 (Größe 8)
  - Jeweils 3 Veranstaltungen pro Liga:
      - Sportjahr 2023 (Abgeschlossen, vollständige Ergebnisse)
      - Sportjahr 2024 (Abgeschlossen, vollständige Ergebnisse)
      - Sportjahr 2025 (Laufend, Runde 1/Beg 1: 5:5-Satzgleichstand)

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

_SPORTJAHRE = [
    (2023, Veranstaltung.Phase.ABGESCHLOSSEN),
    (2024, Veranstaltung.Phase.ABGESCHLOSSEN),
    (2025, Veranstaltung.Phase.LAUFEND),
]


class Command(BaseCommand):
    help = "Legt KO-Test-Ligen (4er und 8er) mit je 3 Saisons für manuelle UI-Tests an (idempotent)."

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

        alle_vereine = list(Verein.objects.all().order_by('id'))
        if len(alle_vereine) < 4:
            self.stdout.write(self.style.ERROR(
                "Mindestens 4 Vereine erforderlich. Bitte zuerst 'seed_testdata' ausführen."
            ))
            return

        disziplin = alle_vereine[0].region.ligen.first().disziplin \
            if alle_vereine[0].region.ligen.exists() else Disziplin.objects.first()
        if disziplin is None:
            disziplin, _ = Disziplin.objects.get_or_create(name="Recurve")

        self.stdout.write(
            self.style.HTTP_INFO("\n── 4er KO-Liga ──────────────────────────────────────────────────────"))
        self._build_ko_liga(
            liga_name="KO-Test-Liga",
            groesse=4,
            vereine=alle_vereine[:4],
            ligaleiter=ligaleiter,
            disziplin=disziplin,
        )

        if len(alle_vereine) >= 8:
            self.stdout.write(
                self.style.HTTP_INFO("\n── 8er KO-Liga ──────────────────────────────────────────────────────"))
            self._build_ko_liga(
                liga_name="KO-Test-Liga-8",
                groesse=8,
                vereine=alle_vereine[:8],
                ligaleiter=ligaleiter,
                disziplin=disziplin,
            )
        else:
            self.stdout.write(self.style.WARNING(
                f"\n  ⚠ Nur {len(alle_vereine)} Vereine vorhanden — 8er Liga wird übersprungen (≥8 benötigt)."
            ))

    def _build_ko_liga(self, liga_name, groesse, vereine, ligaleiter, disziplin):
        liga, created = Liga.objects.get_or_create(
            name=liga_name,
            defaults={
                "region": vereine[0].region,
                "disziplin": disziplin,
                "verantwortlicher": ligaleiter,
                "beschreibung": f"Automatisch angelegte KO-Test-Liga ({groesse}er)",
                "modus": Liga.Modus.KOSYSTEM,
            },
        )
        if liga.modus != Liga.Modus.KOSYSTEM:
            liga.modus = Liga.Modus.KOSYSTEM
            liga.save(update_fields=["modus"])
        self._log(created, "Liga", liga.name)

        for sportjahr, phase in _SPORTJAHRE:
            laufend = (phase == Veranstaltung.Phase.LAUFEND)
            self.stdout.write(f"\n  Sportjahr {sportjahr} ({'Laufend' if laufend else 'Abgeschlossen'})")
            self._build_veranstaltung(
                liga=liga,
                sportjahr=sportjahr,
                groesse=groesse,
                vereine=vereine,
                ligaleiter=ligaleiter,
                phase=phase,
                laufend=laufend,
            )

    def _build_veranstaltung(self, liga, sportjahr, groesse, vereine, ligaleiter, phase, laufend):
        cup_name = f"{liga.name} {sportjahr}"
        v, created = Veranstaltung.objects.get_or_create(
            liga=liga,
            sportjahr=sportjahr,
            defaults={
                "name": cup_name,
                "ligaleiter": ligaleiter,
                "meldedeadline": date(sportjahr, 1, 1),
                "groesse": groesse,
                "phase": phase,
            },
        )
        if v.phase != phase:
            v.phase = phase
            v.save(update_fields=["phase"])
        self._log(created, "  Veranstaltung", v.name)

        mannschaften = []
        for i, verein in enumerate(vereine, start=1):
            m, created = Mannschaft.objects.get_or_create(
                verein=verein,
                sportjahr=sportjahr,
                veranstaltung=v,
                defaults={"nummer": i, "startposition": i},
            )
            if m.startposition != i:
                m.startposition = i
                m.save(update_fields=["startposition"])
            self._log(created, "    Mannschaft", f"{verein.name} (Pos {i})")

            mitglieder = list(Vereinsmitglied.objects.filter(verein=verein)[:3])
            for j, vm in enumerate(mitglieder, start=1):
                mm, created = Mannschaftsmitglied.objects.get_or_create(
                    mannschaft=m, vereinsmitglied=vm, defaults={"rueckennummer": j}
                )
                self._log(created, "      Mitglied", f"{vm.vorname} {vm.nachname} (#{j})")
            mannschaften.append(m)

        wtag, created = Wettkampftag.objects.get_or_create(
            veranstaltung=v, tag=1, defaults={"datum": date(sportjahr, 10, 1), "beginn": "10:00"}
        )
        self._log(created, "  Wettkampftag", f"Tag {wtag.tag} ({wtag.datum})")

        # Bracket immer neu aufbauen (idempotent via delete+create)
        Match.objects.filter(wettkampftag=wtag).delete()

        template = _KO_SPIELPLAENE[groesse]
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

        self.stdout.write(self.style.SUCCESS(
            f"    + KO-Bracket mit {len(matches_by_beg)} Begegnungen angelegt"
        ))

        if laufend:
            self._add_laufend_results(matches_by_beg, mannschaften)
        else:
            self._add_completed_results(matches_by_beg, template)

        self.stdout.write(self.style.SUCCESS(f"    ✓ Veranstaltung {v.name} fertig (Wtag-ID: {wtag.id})"))

    def _add_completed_results(self, matches_by_beg, template):
        """Füllt alle Begegnungen mit Ergebnissen: Heim gewinnt immer (6:4 Satzpunkte)."""
        max_round = max(row[0] for row in template)
        winners = {}
        losers = {}

        for nr, beg, *_, parent_nr, parent_home_beg, parent_away_beg in template:
            home_match, away_match = matches_by_beg[(nr, beg)]
            update_fields = ['satzpunkte', 'matchpunkte', 'vorteil_heim']

            if nr > 1:
                # Gold-Finale (nr == max_round) bekommt die Sieger der Vorrunde, Bronze-Finale
                # (nr == max_round - 1) die Verlierer — konsistent mit der Produktionslogik in
                # scoring.py:_advance_bracket_round (target_round=Bronze, gold_round=Gold).
                is_bronze_finale = (nr == max_round - 1)
                pool = losers if is_bronze_finale else winners
                home_match.mannschaft = pool.get((parent_nr, parent_home_beg))
                away_match.mannschaft = pool.get((parent_nr, parent_away_beg))
                update_fields = ['mannschaft'] + update_fields

            home_match.satzpunkte = 6
            home_match.matchpunkte = 2
            home_match.vorteil_heim = None
            home_match.save(update_fields=update_fields)

            away_match.satzpunkte = 4
            away_match.matchpunkte = 0
            away_match.vorteil_heim = None
            away_match.save(update_fields=update_fields)

            winners[(nr, beg)] = home_match.mannschaft
            losers[(nr, beg)] = away_match.mannschaft

    def _add_laufend_results(self, matches_by_beg, mannschaften):
        """Runde 1, Begegnung 1: 5:5-Satzgleichstand (ohne Vorteil) zum Testen."""
        home, away = matches_by_beg[(1, 1)]
        Passe.objects.filter(match__in=[home, away]).delete()

        home_mms = list(Mannschaftsmitglied.objects.filter(mannschaft=home.mannschaft).order_by('rueckennummer')[:3])
        away_mms = list(Mannschaftsmitglied.objects.filter(mannschaft=away.mannschaft).order_by('rueckennummer')[:3])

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
            f"    + R1/Beg1: 5:5-Satzgleichstand (Match-IDs {home.id}/{away.id})"
        ))
        self.stdout.write(
            f"      Schusszettel: /durchfuehrung/{home.wettkampftag_id}/schusszettel/{home.id}"
        )

    def _log(self, created: bool, typ: str, name: str):
        if created:
            self.stdout.write(self.style.SUCCESS(f"  {typ}: {name}"))
        else:
            self.stdout.write(f"  {typ}: {name} (bereits vorhanden)")
