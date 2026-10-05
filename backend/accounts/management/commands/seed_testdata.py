"""
Management-Command: python manage.py seed_testdata

Legt Testdaten an:
  - 1 Region (Test)
  - 8 Vereine mit je 5 Vereinsmitgliedern
  - 1 Disziplin (Recurve)
  - 1 Liga (Testliga Recurve, Größe 8)
  - 3 Veranstaltungen (2023 + 2024 Abgeschlossen, 2025 Laufend)
  - Je 8 Mannschaften pro Saison, mit 3 aktiven Schützen
  - Vollständige Ergebnisse für alle abgeschlossenen Wettkampftage
  - 2025: Tag 1+2 komplett, Tag 3 halb (3/7 Runden), Tag 4 geplant (Zukunft)

Idempotent: bestehende Objekte werden anhand von Bezeichnern gefunden,
nur fehlende Objekte werden angelegt.
"""

import functools
import random
from collections import defaultdict
from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from einstellungen.models import AppSetting
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied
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

UNTERLIGA_A_VEREINE = [
    "BSV Alpenblick",
    "SV Waldrand",
    "Schützenclub Brückentor",
    "TSG Silberbach",
]

UNTERLIGA_B_VEREINE = [
    "BSC Felsental",
    "SV Moorgrund",
    "Schützengesellschaft Bergheim",
    "AC Lindenhain",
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

# Spielplan-Templates: (nr, begegnung, home_position, away_position)
# Position ist 1-basiert (1 = bestplatzierte Mannschaft nach Startaufstellung/Tabelle)
_SPIELPLAN_8 = [
    (1, 1, 5, 4), (1, 2, 2, 7), (1, 3, 1, 8), (1, 4, 3, 6),
    (2, 1, 3, 5), (2, 2, 8, 4), (2, 3, 7, 1), (2, 4, 6, 2),
    (3, 1, 4, 7), (3, 2, 1, 6), (3, 3, 2, 5), (3, 4, 8, 3),
    (4, 1, 8, 2), (4, 2, 7, 3), (4, 3, 6, 4), (4, 4, 1, 5),
    (5, 1, 7, 6), (5, 2, 5, 8), (5, 3, 3, 2), (5, 4, 4, 1),
    (6, 1, 1, 3), (6, 2, 4, 2), (6, 3, 8, 6), (6, 4, 5, 7),
    (7, 1, 2, 1), (7, 2, 6, 5), (7, 3, 4, 3), (7, 4, 7, 8),
]

_SPIELPLAN_4 = [
    (1, 1, 1, 4), (1, 2, 2, 3),
    (2, 1, 1, 3), (2, 2, 2, 4),
    (3, 1, 1, 2), (3, 2, 3, 4),
    (4, 1, 4, 1), (4, 2, 3, 2),
    (5, 1, 3, 1), (5, 2, 4, 2),
    (6, 1, 2, 1), (6, 2, 4, 3),
]


# ── Satz-/Matchpunkte-Berechnung (identisch zur API-Logik) ──────────────────

def _calc_satz_summe(match: Match, satz_nr: int, passen_by_match: dict) -> int | None:
    passen = [p for p in passen_by_match.get(match.id, []) if p.lfd_nr == satz_nr]
    if not passen:
        return None
    total = 0
    for p in passen:
        if p.ringzahl_pfeil1 is None or p.ringzahl_pfeil2 is None:
            return None
        total += p.ringzahl_pfeil1 + p.ringzahl_pfeil2
    straf = getattr(match, f'strafpunkte_satz{satz_nr}') or 0
    return max(0, total - straf)


def _expected_saetze_count(match_home: Match, match_away: Match, passen_by_match: dict) -> int:
    """Berechnet wie viele Sätze gespielt werden SOLLTEN (1–5) anhand der vorhandenen Pässe."""
    sp_home, sp_away = 0, 0
    for satz in range(1, 6):
        s_home = _calc_satz_summe(match_home, satz, passen_by_match)
        s_away = _calc_satz_summe(match_away, satz, passen_by_match)
        if s_home is None or s_away is None:
            return satz - 1
        if s_home > s_away:
            sp_home += 2
        elif s_away > s_home:
            sp_away += 2
        else:
            sp_home += 1
            sp_away += 1
        if sp_home >= 6 or sp_away >= 6:
            return satz
    return 5


def _actual_saetze_count(match: Match, passen_by_match: dict) -> int:
    passen = passen_by_match.get(match.id, [])
    return max((p.lfd_nr for p in passen), default=0)


def _generate_saetze(
        rng,
        match_home: Match,
        match_away: Match,
        schuetzen_home: list,
        schuetzen_away: list,
) -> list:
    """
    Erzeugt Passe-Objekte für eine Begegnung.
    Stoppt, sobald eine Mannschaft ≥ 6 Satzpunkte erreicht hat.
    Bei 5:5 nach 5 Sätzen (Unentschieden) werden alle 5 Sätze gespielt.
    """
    passen = []
    sp_home, sp_away = 0, 0
    for satz_nr in range(1, 6):
        satz_sum_home = 0
        for mm in schuetzen_home:
            p1, p2 = rng.randint(5, 10), rng.randint(5, 10)
            passen.append(Passe(
                match=match_home, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                ringzahl_pfeil1=p1, ringzahl_pfeil2=p2,
            ))
            satz_sum_home += p1 + p2
        satz_sum_away = 0
        for mm in schuetzen_away:
            p1, p2 = rng.randint(5, 10), rng.randint(5, 10)
            passen.append(Passe(
                match=match_away, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                ringzahl_pfeil1=p1, ringzahl_pfeil2=p2,
            ))
            satz_sum_away += p1 + p2
        if satz_sum_home > satz_sum_away:
            sp_home += 2
        elif satz_sum_away > satz_sum_home:
            sp_away += 2
        else:
            sp_home += 1
            sp_away += 1
        if sp_home >= 6 or sp_away >= 6:
            break
    return passen


def _fixed_saetze(
        match_home: Match,
        match_away: Match,
        schuetzen_home: list,
        schuetzen_away: list,
        satz_winners: list[str],
) -> list:
    """
    Wie `_generate_saetze`, aber vollständig deterministisch: `satz_winners`
    gibt für jeden Satz explizit 'home' oder 'away' als Gewinner vor (feste
    Pfeilwerte 9 für die gewinnende, 5 für die verlierende Mannschaft).
    Stoppt wie im Original, sobald eine Mannschaft ≥ 6 Satzpunkte erreicht.
    Dient reinen Test-/Demo-Zwecken (Issue #71 — Vorteil-Testfall).
    """
    passen = []
    sp_home, sp_away = 0, 0
    for satz_nr, winner in enumerate(satz_winners, start=1):
        home_wert = 9 if winner == 'home' else 5
        away_wert = 9 if winner == 'away' else 5
        for mm in schuetzen_home:
            passen.append(Passe(
                match=match_home, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                ringzahl_pfeil1=home_wert, ringzahl_pfeil2=home_wert,
            ))
        for mm in schuetzen_away:
            passen.append(Passe(
                match=match_away, mannschaftsmitglied=mm, lfd_nr=satz_nr,
                ringzahl_pfeil1=away_wert, ringzahl_pfeil2=away_wert,
            ))
        if winner == 'home':
            sp_home += 2
        else:
            sp_away += 2
        if sp_home >= 6 or sp_away >= 6:
            break
    return passen


def _calc_und_speichere_punkte(match_home: Match, match_away: Match) -> None:
    passen_by_match: dict = defaultdict(list)
    for p in Passe.objects.filter(match__in=[match_home, match_away]):
        passen_by_match[p.match_id].append(p)

    sp_home, sp_away = 0, 0
    for satz in range(1, 6):
        s_home = _calc_satz_summe(match_home, satz, passen_by_match)
        s_away = _calc_satz_summe(match_away, satz, passen_by_match)
        if s_home is None or s_away is None:
            continue
        if s_home > s_away:
            sp_home += 2
        elif s_away > s_home:
            sp_away += 2
        elif s_home > 0 and s_away > 0:
            sp_home += 1
            sp_away += 1

    match_home.satzpunkte = sp_home
    match_away.satzpunkte = sp_away

    if sp_home >= 6:
        match_home.matchpunkte = 2
        match_away.matchpunkte = 0
    elif sp_away >= 6:
        match_home.matchpunkte = 0
        match_away.matchpunkte = 2
    elif sp_home == 5 and sp_away == 5:
        match_home.matchpunkte = 1
        match_away.matchpunkte = 1
    else:
        match_home.matchpunkte = None
        match_away.matchpunkte = None

    match_home.save(update_fields=['satzpunkte', 'matchpunkte'])
    match_away.save(update_fields=['satzpunkte', 'matchpunkte'])


def _get_tabelle(veranstaltung: Veranstaltung) -> list:
    """Vereinfachte Tabellen-Berechnung für Spielplan-Ranking."""
    mannschaften = list(Mannschaft.objects.filter(veranstaltung=veranstaltung).select_related('verein'))
    stats: dict[int, dict] = {
        m.id: {'mp': 0, 'sp_net': 0, 'startposition': m.startposition}
        for m in mannschaften
    }

    match_qs = Match.objects.filter(
        wettkampftag__veranstaltung=veranstaltung,
        matchpunkte__isnull=False,
    ).select_related('wettkampftag', 'mannschaft')

    grouped: dict = defaultdict(list)
    for m in match_qs.order_by('wettkampftag_id', 'nr', 'begegnung'):
        grouped[(m.wettkampftag_id, m.nr, m.begegnung)].append(m)

    for pair in grouped.values():
        if len(pair) != 2:
            continue
        m1, m2 = pair[0], pair[1]
        sp1 = m1.satzpunkte or 0
        sp2 = m2.satzpunkte or 0
        if m1.mannschaft_id in stats:
            stats[m1.mannschaft_id]['mp'] += m1.matchpunkte or 0
            stats[m1.mannschaft_id]['sp_net'] += sp1 - sp2
        if m2.mannschaft_id in stats:
            stats[m2.mannschaft_id]['mp'] += m2.matchpunkte or 0
            stats[m2.mannschaft_id]['sp_net'] += sp2 - sp1

    def _cmp(a: Mannschaft, b: Mannschaft) -> int:
        sa, sb = stats[a.id], stats[b.id]
        if sa['mp'] != sb['mp']:
            return -1 if sa['mp'] > sb['mp'] else 1
        if sa['sp_net'] != sb['sp_net']:
            return -1 if sa['sp_net'] > sb['sp_net'] else 1
        pa = sa.get('startposition') or 999
        pb = sb.get('startposition') or 999
        return -1 if pa < pb else (1 if pa > pb else 0)

    mannschaften.sort(key=functools.cmp_to_key(_cmp))
    return mannschaften


class Command(BaseCommand):
    help = "Legt umfangreiche Testdaten für alle Wettkampfphasen an (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--admin-username",
            default="admin",
            help="Benutzername des Admin-Users als Ligaleiter (default: admin)",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_testdata darf nur im DEBUG-Modus ausgeführt werden (DEBUG=True)."
            )
        admin_username = options["admin_username"]
        rng = random.Random(42)  # deterministisch für Reproduzierbarkeit

        self.stdout.write("Lege Testdaten an…\n")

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
            identifier = f"TEST{i + 1:03d}"
            verein, created = Verein.objects.get_or_create(
                identifier=identifier,
                defaults={"name": vereinsname, "region": region},
            )
            self._log(created, "Verein", verein.name)

            mitglieder = []
            for j in range(5):
                mitgliedsnummer = f"TEST{i + 1:03d}-{j + 1:02d}"
                vorname = VORNAMEN[(i * 5 + j) % len(VORNAMEN)]
                nachname = NACHNAMEN[(i * 7 + j * 3) % len(NACHNAMEN)]
                geburtsjahr = 1970 + rng.randint(0, 40)
                # Monat/Tag werden nicht mehr gespeichert (Issue #91); die Zufallsaufrufe bleiben,
                # damit die übrigen Seed-Daten reproduzierbar identisch bleiben.
                rng.randint(1, 12), rng.randint(1, 28)
                vm, created = Vereinsmitglied.objects.get_or_create(
                    mitgliedsnummer=mitgliedsnummer,
                    defaults={
                        "vorname": vorname,
                        "nachname": nachname,
                        "geburtsjahr": geburtsjahr,
                        "nationalitaet": "DE",
                        "verein": verein,
                        "beitrittsdatum": date(2020, 1, 1),
                    },
                )
                mitglieder.append(vm)
                self._log(created, "  Vereinsmitglied", f"{vm.vorname} {vm.nachname}")

            vereine.append((verein, mitglieder))

        # ── 6. Saisons anlegen ────────────────────────────────────────────────
        # Saison 2023: Abgeschlossen, alle 4 Tags vollständig
        # Saison 2024: Abgeschlossen, alle 4 Tags vollständig
        # Saison 2025: Laufend — Tag1+2 komplett, Tag3 halb (3/7 Runden), Tag4 Zukunft
        seasons = [
            {
                'sportjahr': 2023,
                'phase': Veranstaltung.Phase.ABGESCHLOSSEN,
                'wettkampftage': [
                    {'tag': 1, 'datum': date(2023, 9, 17), 'rounds_done': 7},
                    {'tag': 2, 'datum': date(2023, 11, 5), 'rounds_done': 7},
                    {'tag': 3, 'datum': date(2024, 1, 21), 'rounds_done': 7},
                    {'tag': 4, 'datum': date(2024, 3, 10), 'rounds_done': 7},
                ],
            },
            {
                'sportjahr': 2024,
                'phase': Veranstaltung.Phase.ABGESCHLOSSEN,
                'wettkampftage': [
                    {'tag': 1, 'datum': date(2024, 9, 22), 'rounds_done': 7},
                    {'tag': 2, 'datum': date(2024, 11, 10), 'rounds_done': 7},
                    {'tag': 3, 'datum': date(2025, 1, 19), 'rounds_done': 7},
                    {'tag': 4, 'datum': date(2025, 3, 16), 'rounds_done': 7},
                ],
            },
            {
                'sportjahr': 2025,
                'phase': Veranstaltung.Phase.LAUFEND,
                'wettkampftage': [
                    {'tag': 1, 'datum': date(2025, 10, 5), 'rounds_done': 7},
                    {'tag': 2, 'datum': date(2026, 1, 18), 'rounds_done': 7},
                    {'tag': 3, 'datum': date(2026, 3, 22), 'rounds_done': 3},  # halb durch
                    {'tag': 4, 'datum': date(2026, 8, 31), 'rounds_done': 0},  # Zukunft
                ],
            },
        ]

        for season in seasons:
            self._seed_season(rng, liga, ligaleiter, vereine, season)

        # ── 7. Unterligen (unterhalb Testliga) ───────────────────────────────
        # Hierarchie: Testliga → Unterliga A → Unterliga B
        # Zwei 4er-Unterligen mit 2024-Ergebnissen + leerer 2025-Veranstaltung,
        # damit "Mannschaften aus Vorjahr übernehmen" direkt testbar ist.
        unterliga_a = self._seed_unterliga(
            rng, liga, ligaleiter, region, disziplin,
            'Unterliga A Recurve', 'ULA', UNTERLIGA_A_VEREINE,
        )
        self._seed_unterliga(
            rng, unterliga_a, ligaleiter, region, disziplin,
            'Unterliga B Recurve', 'ULB', UNTERLIGA_B_VEREINE,
        )

        # ── Vorteil-Demo (Issue #71) ──────────────────────────────────────────
        self._seed_vorteil_demo(ligaleiter, region, disziplin)

        # ── Aktuelles Sportjahr setzen (laufende Saison) ──────────────────────
        laufende = next((s for s in seasons if s['phase'] == Veranstaltung.Phase.LAUFEND), None)
        if laufende:
            AppSetting.set('aktuelles_sportjahr', str(laufende['sportjahr']))
            self.stdout.write(
                self.style.SUCCESS(f"\n  → aktuelles_sportjahr = {laufende['sportjahr']}")
            )

        self.stdout.write(self.style.SUCCESS("\n✓ Testdaten erfolgreich angelegt."))
        self.stdout.write("\nSaisons:")
        for s in seasons:
            phase_label = {1: 'Geplant', 2: 'Laufend', 3: 'Abgeschlossen'}[s['phase']]
            self.stdout.write(f"  {s['sportjahr']}/{s['sportjahr'] + 1} — {phase_label}")
        self.stdout.write("\nLiga-Hierarchie:")
        self.stdout.write("  Testliga Recurve → Unterliga A Recurve → Unterliga B Recurve")
        self.stdout.write("  Unterliga A + B: je 2024 (Abgeschlossen) + 2025 (Geplant, leer)")

    def _seed_season(self, rng, liga, ligaleiter, vereine, season):
        sportjahr = season['sportjahr']
        phase = season['phase']
        self.stdout.write(f"\n── Saison {sportjahr}/{sportjahr + 1} ─────────────────────────────────")

        # Veranstaltung
        va, created = Veranstaltung.objects.get_or_create(
            liga=liga,
            sportjahr=sportjahr,
            defaults={
                "name": f"Testliga Recurve {sportjahr}",
                "meldedeadline": date(sportjahr, 9, 1),
                "groesse": 8,
                "phase": phase,
            },
        )
        self._log(created, "Veranstaltung", va.name)
        # Phase aktualisieren falls nötig
        if va.phase != phase:
            va.phase = phase
            va.save(update_fields=["phase"])
            self.stdout.write(f"  → Phase auf {phase} gesetzt")

        # Wettkampftage mit update_or_create (Datum kann sich geändert haben)
        for wt_def in season['wettkampftage']:
            ausrichter = vereine[(wt_def['tag'] - 1) % len(vereine)][0]
            wtag, created = Wettkampftag.objects.update_or_create(
                veranstaltung=va,
                tag=wt_def['tag'],
                defaults={
                    "datum": wt_def['datum'],
                    "ortsname": ausrichter.name,
                    "strasse": f"Schützenstraße {wt_def['tag']}",
                    "plz": f"1234{wt_def['tag']}",
                    "beginn": "10:00",
                    "ausrichter": ausrichter,
                },
            )
            self._log(created, "Wettkampftag", f"Tag {wtag.tag} ({wtag.datum})")

        # Mannschaften für diese Saison
        mannschaften = []
        for i, (verein, mitglieder) in enumerate(vereine):
            mannschaft, created = Mannschaft.objects.get_or_create(
                verein=verein,
                sportjahr=sportjahr,
                veranstaltung=va,
                defaults={"nummer": i + 1, "startposition": i + 1},
            )
            if mannschaft.startposition is None:
                mannschaft.startposition = i + 1
                mannschaft.save(update_fields=["startposition"])

            self._log(created, "Mannschaft", f"{verein.name} ({sportjahr})")

            # Mannschaftsmitglieder — alle 5 anlegen
            for j, vm in enumerate(mitglieder):
                mm, created = Mannschaftsmitglied.objects.get_or_create(
                    mannschaft=mannschaft,
                    vereinsmitglied=vm,
                    defaults={"rueckennummer": j + 1},
                )
                self._log(created, "    Mitglied", f"{vm.vorname} {vm.nachname} (#{j + 1})")
            mannschaften.append(mannschaft)

        # Spielpläne + Ergebnisse für jeden Wettkampftag
        wtage = list(Wettkampftag.objects.filter(veranstaltung=va).order_by('tag'))
        for wt_def, wtag in zip(season['wettkampftage'], wtage):
            rounds_done = wt_def['rounds_done']
            if rounds_done == 0:
                self.stdout.write(f"  Wettkampftag {wtag.tag}: kein Spielplan (geplant)")
                continue
            self._seed_spielplan_und_ergebnisse(rng, va, wtag, mannschaften, rounds_done)

    def _seed_spielplan_und_ergebnisse(self, rng, va, wtag, mannschaften, rounds_done):
        """Erstellt Spielplan (Matches) und Pässe für einen Wettkampftag."""
        # Aktuelles Ranking für Spielplan-Erzeugung
        ranked = _get_tabelle(va)
        if not ranked:
            # Noch keine Ergebnisse → nach Startaufstellung sortieren
            ranked = sorted(mannschaften, key=lambda m: (m.startposition or 999, m.id))

        self.stdout.write(
            f"  Wettkampftag {wtag.tag} ({wtag.datum}): "
            f"{'vollständig' if rounds_done == 7 else f'{rounds_done}/7 Runden'}"
        )

        # ── Spielplan erstellen (idempotent) ──────────────────────────────────
        existing_nrs = set(
            Match.objects.filter(wettkampftag=wtag).values_list('nr', flat=True)
        )
        new_matches = []
        for nr, begegnung, home_pos, away_pos in _SPIELPLAN_8:
            if nr in existing_nrs:
                continue
            home_m = ranked[home_pos - 1]
            away_m = ranked[away_pos - 1]
            scheibe_home = (begegnung - 1) * 2 + 1
            scheibe_away = (begegnung - 1) * 2 + 2
            new_matches.append(Match(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=home_m, scheibennummer=scheibe_home,
            ))
            new_matches.append(Match(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=away_m, scheibennummer=scheibe_away,
            ))
        if new_matches:
            Match.objects.bulk_create(new_matches)
            self.stdout.write(f"    + {len(new_matches)} Matches angelegt")

        if rounds_done == 0:
            return

        # ── Pässe für abgeschlossene Runden erstellen ─────────────────────────
        # 3 aktive Schützen pro Mannschaft (Rückennummern 1-3)
        schuetzen_by_mannschaft: dict[int, list[Mannschaftsmitglied]] = {}
        for m in mannschaften:
            mms = list(
                Mannschaftsmitglied.objects.filter(mannschaft=m)
                .order_by('rueckennummer')[:3]
            )
            schuetzen_by_mannschaft[m.id] = mms

        matches_qs = list(
            Match.objects.filter(wettkampftag=wtag)
            .order_by('nr', 'begegnung', 'scheibennummer')
        )

        # Begegnungspaare aufbauen (home = ungerade Scheibennummer)
        pairs: dict[tuple, list[Match]] = defaultdict(list)
        for m in matches_qs:
            if m.nr <= rounds_done:
                pairs[(m.nr, m.begegnung)].append(m)

        # Alle vorhandenen Pässe laden
        all_passen = list(Passe.objects.filter(match__in=matches_qs))
        passen_by_match: dict[int, list] = defaultdict(list)
        for p in all_passen:
            passen_by_match[p.match_id].append(p)

        new_passen = []
        to_recalc: list[tuple[Match, Match]] = []

        for pair_matches in pairs.values():
            if len(pair_matches) != 2:
                continue
            home = next((m for m in pair_matches if m.scheibennummer % 2 == 1), pair_matches[0])
            away = next((m for m in pair_matches if m.scheibennummer % 2 == 0), pair_matches[1])

            actual = _actual_saetze_count(home, passen_by_match)
            if actual == 0:
                # Noch keine Pässe → neu generieren
                new_passen.extend(_generate_saetze(
                    rng, home, away,
                    schuetzen_by_mannschaft.get(home.mannschaft_id, []),
                    schuetzen_by_mannschaft.get(away.mannschaft_id, []),
                ))
                to_recalc.append((home, away))
            else:
                expected = _expected_saetze_count(home, away, passen_by_match)
                if actual != expected:
                    # Falsche Satzanzahl → Pässe löschen und neu generieren
                    Passe.objects.filter(match__in=[home, away]).delete()
                    passen_by_match[home.id] = []
                    passen_by_match[away.id] = []
                    fresh = _generate_saetze(
                        rng, home, away,
                        schuetzen_by_mannschaft.get(home.mannschaft_id, []),
                        schuetzen_by_mannschaft.get(away.mannschaft_id, []),
                    )
                    new_passen.extend(fresh)
                    # Update passen_by_match so that recalc can see the new data
                    for p in fresh:
                        passen_by_match[p.match_id].append(p)
                    # Reset matchpunkte so recalc runs
                    home.matchpunkte = None
                    away.matchpunkte = None
                    to_recalc.append((home, away))
                elif home.matchpunkte is None or away.matchpunkte is None:
                    to_recalc.append((home, away))

        if new_passen:
            Passe.objects.bulk_create(new_passen)
            self.stdout.write(f"    + {len(new_passen)} Pässe angelegt")

        # ── Satz- und Matchpunkte berechnen ───────────────────────────────────
        updated = 0
        for home, away in to_recalc:
            _calc_und_speichere_punkte(home, away)
            updated += 1

        if updated:
            self.stdout.write(f"    ✓ {updated} Begegnungen ausgewertet")

    def _seed_unterliga(self, rng, uebergeordnete_liga, ligaleiter, region, disziplin, liga_name, prefix, vereinsnamen):
        """Legt eine 4er-Unterliga mit 2024 (Abgeschlossen) und 2025 (Geplant, leer) an."""
        self.stdout.write(f"\n── {liga_name} ──────────────────────────────────────────")

        liga, created = Liga.objects.get_or_create(
            name=liga_name,
            defaults={
                'region': region,
                'disziplin': disziplin,
                'uebergeordnete_liga': uebergeordnete_liga,
                'verantwortlicher': ligaleiter,
                'beschreibung': f'Unterliga unterhalb {uebergeordnete_liga.name}',
            },
        )
        self._log(created, 'Liga', liga.name)
        if liga.uebergeordnete_liga_id != uebergeordnete_liga.id:
            liga.uebergeordnete_liga = uebergeordnete_liga
            liga.save(update_fields=['uebergeordnete_liga'])

        # 4 Vereine + je 5 Mitglieder
        vereine = []
        for i, vereinsname in enumerate(vereinsnamen):
            identifier = f'{prefix}{i + 1:03d}'
            verein, created = Verein.objects.get_or_create(
                identifier=identifier,
                defaults={'name': vereinsname, 'region': region},
            )
            self._log(created, 'Verein', verein.name)

            mitglieder = []
            for j in range(5):
                nr = f'{prefix}{i + 1:03d}-{j + 1:02d}'
                vorname = VORNAMEN[(i * 5 + j + 20) % len(VORNAMEN)]
                nachname = NACHNAMEN[(i * 7 + j * 3 + 15) % len(NACHNAMEN)]
                geburtsjahr = 1975 + rng.randint(0, 35)
                rng.randint(1, 12), rng.randint(1, 28)  # Zufallsfolge unverändert (Issue #91)
                vm, created = Vereinsmitglied.objects.get_or_create(
                    mitgliedsnummer=nr,
                    defaults={
                        'vorname': vorname,
                        'nachname': nachname,
                        'geburtsjahr': geburtsjahr,
                        'nationalitaet': 'DE',
                        'verein': verein,
                        'beitrittsdatum': date(2020, 1, 1),
                    },
                )
                mitglieder.append(vm)
                self._log(created, '  Vereinsmitglied', f'{vm.vorname} {vm.nachname}')
            vereine.append((verein, mitglieder))

        # 2024: Abgeschlossen mit vollständigen Ergebnissen (6 Runden)
        self._seed_unterliga_saison(rng, liga, ligaleiter, vereine, sportjahr=2024,
                                    phase=Veranstaltung.Phase.ABGESCHLOSSEN, rounds_done=6)

        # 2025: Geplant, leer — "Aus Vorjahr übernehmen" kann hier getestet werden
        self._seed_unterliga_saison(rng, liga, ligaleiter, vereine, sportjahr=2025,
                                    phase=Veranstaltung.Phase.GEPLANT, rounds_done=0)
        return liga

    def _seed_unterliga_saison(self, rng, liga, ligaleiter, vereine, sportjahr, phase, rounds_done):
        """Legt eine einzelne Saison für eine 4er-Unterliga an."""
        va, created = Veranstaltung.objects.get_or_create(
            liga=liga,
            sportjahr=sportjahr,
            defaults={
                'name': f'{liga.name} {sportjahr}',
                'meldedeadline': date(sportjahr, 9, 1),
                'groesse': 4,
                'phase': phase,
            },
        )
        self._log(created, 'Veranstaltung', va.name)
        if va.phase != phase:
            va.phase = phase
            va.save(update_fields=['phase'])

        if rounds_done == 0:
            self.stdout.write(f'  {va.name}: leer (Geplant)')
            return

        # Wettkampftag anlegen
        wtag, created = Wettkampftag.objects.update_or_create(
            veranstaltung=va, tag=1,
            defaults={
                'datum': date(sportjahr, 9, 28),
                'ortsname': vereine[0][0].name,
                'beginn': '10:00',
                'ausrichter': vereine[0][0],
            },
        )
        self._log(created, 'Wettkampftag', f'Tag {wtag.tag} ({wtag.datum})')

        # 4 Mannschaften
        mannschaften = []
        for i, (verein, mitglieder) in enumerate(vereine):
            mannschaft, created = Mannschaft.objects.get_or_create(
                verein=verein,
                sportjahr=sportjahr,
                veranstaltung=va,
                defaults={'nummer': i + 1, 'startposition': i + 1},
            )
            if mannschaft.startposition is None:
                mannschaft.startposition = i + 1
                mannschaft.save(update_fields=['startposition'])
            self._log(created, 'Mannschaft', f'{verein.name} ({sportjahr})')

            for j, vm in enumerate(mitglieder[:3]):
                mm, created = Mannschaftsmitglied.objects.get_or_create(
                    mannschaft=mannschaft,
                    vereinsmitglied=vm,
                    defaults={'rueckennummer': j + 1},
                )
                self._log(created, '  Mitglied', f'{vm.vorname} {vm.nachname}')
            mannschaften.append(mannschaft)

        # Spielplan + Ergebnisse für alle 6 Runden
        ranked = sorted(mannschaften, key=lambda m: (m.startposition or 999, m.id))
        existing_nrs = set(Match.objects.filter(wettkampftag=wtag).values_list('nr', flat=True))
        new_matches = []
        for nr, begegnung, home_pos, away_pos in _SPIELPLAN_4:
            if nr in existing_nrs:
                continue
            home_m = ranked[home_pos - 1]
            away_m = ranked[away_pos - 1]
            new_matches.append(Match(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=home_m, scheibennummer=(begegnung - 1) * 2 + 1,
            ))
            new_matches.append(Match(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=away_m, scheibennummer=(begegnung - 1) * 2 + 2,
            ))
        if new_matches:
            Match.objects.bulk_create(new_matches)
            self.stdout.write(f'    + {len(new_matches)} Matches angelegt')

        schuetzen_by_mannschaft: dict[int, list] = {
            m.id: list(Mannschaftsmitglied.objects.filter(mannschaft=m).order_by('rueckennummer')[:3])
            for m in mannschaften
        }
        matches_qs = list(Match.objects.filter(wettkampftag=wtag).order_by('nr', 'begegnung', 'scheibennummer'))
        passen_by_match: dict[int, list] = defaultdict(list)
        for p in Passe.objects.filter(match__in=matches_qs):
            passen_by_match[p.match_id].append(p)

        pairs: dict[tuple, list] = defaultdict(list)
        for m in matches_qs:
            if m.nr <= rounds_done:
                pairs[(m.nr, m.begegnung)].append(m)

        new_passen = []
        to_recalc: list[tuple] = []
        for pair_matches in pairs.values():
            if len(pair_matches) != 2:
                continue
            home = next((m for m in pair_matches if m.scheibennummer % 2 == 1), pair_matches[0])
            away = next((m for m in pair_matches if m.scheibennummer % 2 == 0), pair_matches[1])
            if not passen_by_match.get(home.id):
                new_passen.extend(_generate_saetze(
                    rng, home, away,
                    schuetzen_by_mannschaft.get(home.mannschaft_id, []),
                    schuetzen_by_mannschaft.get(away.mannschaft_id, []),
                ))
                to_recalc.append((home, away))
            elif home.matchpunkte is None:
                to_recalc.append((home, away))

        if new_passen:
            Passe.objects.bulk_create(new_passen)
            self.stdout.write(f'    + {len(new_passen)} Pässe angelegt')

        for home, away in to_recalc:
            _calc_und_speichere_punkte(home, away)
        if to_recalc:
            self.stdout.write(f'    ✓ {len(to_recalc)} Begegnungen ausgewertet')

    def _seed_vorteil_demo(self, ligaleiter, region, disziplin):
        """Eigenständige 4er-Liga mit vollständig deterministischen (nicht
        zufälligen) Ergebnissen, die absichtlich einen echten Gleichstand
        (Matchpunkte + Satzdifferenz) zwischen den Mannschaften 'Vorteil A'
        und 'Vorteil B' erzeugen — bei dem der automatische direkte
        Vergleich (Head-to-Head) eindeutig 'Vorteil B' favorisiert.

        Dient als manueller Testfall für den Tabellen-Vorteil (Issue #71):
        In der Durchführungs-Tabelle des angelegten Wettkampftags erscheinen
        'Vorteil A' und 'Vorteil B' gleichauf (B vor A durch H2H) — über den
        Stern-Button kann für 'Vorteil A' ein manueller Vorteil gesetzt
        werden, wodurch A vor B rückt.
        """
        liga, created = Liga.objects.get_or_create(
            name='Vorteil-Demo Liga',
            defaults={
                'region': region,
                'disziplin': disziplin,
                'verantwortlicher': ligaleiter,
                'beschreibung': 'Testfall für den manuellen Tabellen-Vorteil bei Gleichstand (Issue #71).',
            },
        )
        self._log(created, 'Liga', liga.name)

        team_namen = ['Vorteil A', 'Vorteil B', 'Vorteil C', 'Vorteil D']
        vereine = []
        for i, name in enumerate(team_namen):
            verein, created = Verein.objects.get_or_create(
                identifier=f'VORTEIL{i + 1:02d}',
                defaults={'name': name, 'region': region},
            )
            self._log(created, 'Verein', verein.name)
            mitglieder = []
            for j in range(3):
                mitgliedsnummer = f'VORTEIL{i + 1:02d}-{j + 1:02d}'
                vm, created = Vereinsmitglied.objects.get_or_create(
                    mitgliedsnummer=mitgliedsnummer,
                    defaults={
                        'vorname': VORNAMEN[(i * 3 + j) % len(VORNAMEN)],
                        'nachname': NACHNAMEN[(i * 5 + j) % len(NACHNAMEN)],
                        'geburtsjahr': 1990,
                        'nationalitaet': 'DE',
                        'verein': verein,
                        'beitrittsdatum': date(2020, 1, 1),
                    },
                )
                mitglieder.append(vm)
            vereine.append((verein, mitglieder))

        sportjahr = 2025
        va, created = Veranstaltung.objects.get_or_create(
            liga=liga,
            sportjahr=sportjahr,
            defaults={
                'name': f'{liga.name} {sportjahr}',
                'meldedeadline': date(sportjahr, 9, 1),
                'groesse': 4,
                'phase': Veranstaltung.Phase.LAUFEND,
            },
        )
        self._log(created, 'Veranstaltung', va.name)

        wtag, created = Wettkampftag.objects.update_or_create(
            veranstaltung=va, tag=1,
            defaults={
                'datum': date.today(),
                'ortsname': vereine[0][0].name,
                'beginn': '10:00',
                'ausrichter': vereine[0][0],
            },
        )
        self._log(created, 'Wettkampftag', f'Tag {wtag.tag} ({wtag.datum})')

        mannschaften = []
        for i, (verein, mitglieder) in enumerate(vereine):
            mannschaft, created = Mannschaft.objects.get_or_create(
                verein=verein, sportjahr=sportjahr, veranstaltung=va,
                defaults={'nummer': i + 1, 'startposition': i + 1},
            )
            self._log(created, 'Mannschaft', f'{verein.name} ({sportjahr})')
            for j, vm in enumerate(mitglieder):
                Mannschaftsmitglied.objects.get_or_create(
                    mannschaft=mannschaft, vereinsmitglied=vm,
                    defaults={'rueckennummer': j + 1},
                )
            mannschaften.append(mannschaft)

        # Reihenfolge A, B, C, D fest über die Startposition (1..4)
        ranked = sorted(mannschaften, key=lambda m: m.startposition or 999)
        a, b, c, d = ranked

        existing_nrs = set(Match.objects.filter(wettkampftag=wtag).values_list('nr', flat=True))
        new_matches = []
        for nr, begegnung, home_pos, away_pos in _SPIELPLAN_4:
            if nr in existing_nrs:
                continue
            home_m = ranked[home_pos - 1]
            away_m = ranked[away_pos - 1]
            new_matches.append(Match(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=home_m, scheibennummer=(begegnung - 1) * 2 + 1,
            ))
            new_matches.append(Match(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=away_m, scheibennummer=(begegnung - 1) * 2 + 2,
            ))
        if new_matches:
            Match.objects.bulk_create(new_matches)
            self.stdout.write(f'    + {len(new_matches)} Matches angelegt')

        # Feste (nicht-zufällige) Satzgewinner je Runde, ausschließlich anhand
        # der Mannschafts-Position im Spielplan-Template konstruiert — siehe
        # Docstring: erzeugt exakten Gleichstand A/B mit entscheidendem H2H
        # zugunsten B. 'home'/'away' beziehen sich auf die jeweilige Begegnung.
        satz_winners_by_round = {
            (1, 1): ['home', 'away', 'home', 'home'],  # A(home) vs D(away): A gewinnt 6:2
            (1, 2): ['home', 'away', 'home', 'home'],  # B(home) vs C(away): B gewinnt 6:2
            (2, 1): ['home', 'away', 'home', 'home'],  # A(home) vs C(away): A gewinnt 6:2
            (2, 2): ['home', 'away', 'home', 'home'],  # B(home) vs D(away): B gewinnt 6:2
            (3, 1): ['away', 'home', 'away', 'away'],  # A(home) vs B(away): B gewinnt 6:2 (H2H #1)
            (3, 2): ['home', 'away', 'home', 'home'],  # C(home) vs D(away): C gewinnt 6:2
            (4, 1): ['away', 'home', 'away', 'away'],  # D(home) vs A(away): A gewinnt 6:2
            (4, 2): ['home', 'away', 'home', 'home'],  # C(home) vs B(away): C gewinnt 6:2 (B verliert)
            (5, 1): ['away', 'home', 'away', 'away'],  # C(home) vs A(away): A gewinnt 6:2
            (5, 2): ['home', 'away', 'home', 'home'],  # D(home) vs B(away): D gewinnt 6:2 (B verliert)
            (6, 1): ['home', 'away', 'home', 'home'],  # B(home) vs A(away): B gewinnt 6:2 (H2H #2)
            (6, 2): ['home', 'away', 'home', 'home'],  # D(home) vs C(away): D gewinnt 6:2
        }

        schuetzen_by_mannschaft: dict[int, list] = {
            m.id: list(Mannschaftsmitglied.objects.filter(mannschaft=m).order_by('rueckennummer')[:3])
            for m in mannschaften
        }
        matches_qs = list(Match.objects.filter(wettkampftag=wtag).order_by('nr', 'begegnung', 'scheibennummer'))
        pairs: dict[tuple, list] = defaultdict(list)
        for m in matches_qs:
            pairs[(m.nr, m.begegnung)].append(m)

        new_passen = []
        to_recalc: list[tuple] = []
        for (nr, begegnung), pair_matches in pairs.items():
            if len(pair_matches) != 2:
                continue
            home = next((m for m in pair_matches if m.scheibennummer % 2 == 1), pair_matches[0])
            away = next((m for m in pair_matches if m.scheibennummer % 2 == 0), pair_matches[1])
            if Passe.objects.filter(match=home).exists():
                if home.matchpunkte is None:
                    to_recalc.append((home, away))
                continue
            new_passen.extend(_fixed_saetze(
                home, away,
                schuetzen_by_mannschaft.get(home.mannschaft_id, []),
                schuetzen_by_mannschaft.get(away.mannschaft_id, []),
                satz_winners_by_round[(nr, begegnung)],
            ))
            to_recalc.append((home, away))

        if new_passen:
            Passe.objects.bulk_create(new_passen)
            self.stdout.write(f'    + {len(new_passen)} Pässe angelegt (deterministisch)')

        for home, away in to_recalc:
            _calc_und_speichere_punkte(home, away)
        if to_recalc:
            self.stdout.write(f'    ✓ {len(to_recalc)} Begegnungen ausgewertet')

        self.stdout.write(
            self.style.SUCCESS(
                f"  → Vorteil-Testfall bereit: '{a.verein.name}' und '{b.verein.name}' stehen in "
                f"'{va.name}' (Tag {wtag.tag}) bei Matchpunkten und Satzdifferenz exakt gleich; "
                f"ohne Vorteil steht '{b.verein.name}' aufgrund des direkten Vergleichs vorne."
            )
        )

    def _log(self, created: bool, typ: str, name: str):
        if created:
            self.stdout.write(self.style.SUCCESS(f"  + {typ}: {name}"))
        else:
            self.stdout.write(f"    {typ}: {name} (bereits vorhanden)")
