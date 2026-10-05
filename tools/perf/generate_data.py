"""Datengenerator für die Performance-Analyse (Issue #100).

Läuft IM App-Container der Perf-Umgebung (siehe README.md):
    docker compose -f tools/perf/docker-compose.perf.yml exec app python /perf/generate_data.py

Erzeugt ein realistisches, deterministisches Datenvolumen (Seed 42) in der Perf-Datenbank:
  * Regionen-Hierarchie Bund -> 4 Landesverbände -> 20 Bezirke
  * 25 Satzsystem-Ligen mit je einer 8er-Veranstaltung pro Sportjahr (aktuelles + Vorjahr),
    5 Wettkampftage (je 28 Begegnungen), Spielplan aus dem Produktions-Template (_SPIELPLAN_8)
  * ca. 140 Vereine mit je 18 Mitgliedern, je Mannschaft 6 Mitglieder
  * Pfeilwerte (Passen) für alle abgeschlossenen Matches, Punkte über die echte Scoring-Logik
  * Benutzer (Admin, Ligaleiter, Sportleiter) und Nachrichten für die Verwaltungslisten

Bricht ab, wenn bereits Ligen existieren (frische Datenbank: `down -v`). Nur für die lokale
Messumgebung gedacht, nie gegen eine echte Datenbank ausführen.
"""
import datetime
import json
import os
import random
import sys
import time

sys.path.insert(0, '/app')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.auth.hashers import make_password  # noqa: E402
from django.contrib.auth.models import Group  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import transaction  # noqa: E402

from einstellungen.models import AppSetting  # noqa: E402
from nachrichten.models import Nachricht  # noqa: E402
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied  # noqa: E402
from wettkampf.api._constants import _SPIELPLAN_8  # noqa: E402
from wettkampf.api.scoring import _calc_und_speichere_punkte  # noqa: E402
from wettkampf.models import (  # noqa: E402
    Disziplin, Liga, Mannschaft, Mannschaftsmitglied, Match, Passe, Veranstaltung, Wettkampftag,
)

SEED = 42
SPORTJAHR = 2025
N_LANDESVERBAENDE = 4
N_BEZIRKE_PRO_LV = 5
N_VEREINE_PRO_BEZIRK = 7
MITGLIEDER_PRO_VEREIN = 18
MITGLIEDER_PRO_MANNSCHAFT = 6
TAGE = 5
GESPIELTE_TAGE_AKTUELL = 3  # aktuelles Sportjahr: Tag 1-3 mit Ergebnissen, Tag 4-5 nur Spielplan

VORNAMEN = ['Anna', 'Ben', 'Clara', 'David', 'Emma', 'Felix', 'Greta', 'Hans', 'Ida', 'Jonas', 'Klara',
            'Lukas', 'Mia', 'Noah', 'Olga', 'Paul', 'Rita', 'Sven', 'Tina', 'Uwe']
NACHNAMEN = ['Bauer', 'Becker', 'Fischer', 'Hoffmann', 'Koch', 'Krüger', 'Lang', 'Maier', 'Neumann',
             'Richter', 'Schmidt', 'Schneider', 'Schulz', 'Wagner', 'Weber', 'Wolf', 'Zimmermann']
ORTE = ['Nord', 'Süd', 'Ost', 'West', 'Mitte', 'Berg', 'Tal', 'Wald', 'See', 'Burg', 'Hain', 'Au']


def log(msg: str) -> None:
    print(f'[{time.strftime("%H:%M:%S")}] {msg}', flush=True)


def mitglied_kwargs(rng: random.Random) -> dict:
    """Passt sich dem Modell an: `geburtsdatum` (alt) oder `geburtsjahr` (nach Issue #91)."""
    jahr = rng.randint(1950, 2012)
    felder = {f.name for f in Vereinsmitglied._meta.get_fields()}
    if 'geburtsjahr' in felder:
        return {'geburtsjahr': jahr}
    return {'geburtsdatum': datetime.date(jahr, rng.randint(1, 12), rng.randint(1, 28))}


@transaction.atomic
def main() -> None:
    if Liga.objects.exists():
        sys.exit('Abbruch: Es existieren bereits Ligen. Frische Perf-Datenbank verwenden (down -v).')

    rng = random.Random(SEED)
    start = time.time()
    User = get_user_model()
    pw_hash = make_password('perf-pass-123')

    call_command('seed_roles', verbosity=0)
    call_command('seed_disziplinen', verbosity=0)
    disziplin = Disziplin.objects.get(name='Recurve')
    AppSetting.objects.update_or_create(key='aktuelles_sportjahr', defaults={'value': str(SPORTJAHR)})

    # --- Regionen ---------------------------------------------------------------------------
    bund = Region.objects.create(region_name='Bundesverband', region_kuerzel='DSB', region_typ='Bund')
    landesverbaende, bezirke_je_lv = [], {}
    for lv_i in range(N_LANDESVERBAENDE):
        lv = Region.objects.create(
            region_name=f'Landesverband {lv_i + 1}', region_kuerzel=f'L{lv_i + 1}',
            region_typ='Landesverband', region_uebergeordnet=bund,
        )
        landesverbaende.append(lv)
        bezirke_je_lv[lv.pk] = [
            Region.objects.create(
                region_name=f'Bezirk {lv_i + 1}.{b + 1}', region_kuerzel=f'B{b + 1}',
                region_typ='Bezirk', region_uebergeordnet=lv,
            )
            for b in range(N_BEZIRKE_PRO_LV)
        ]
    alle_bezirke = [b for bs in bezirke_je_lv.values() for b in bs]
    lv_von_bezirk = {b.pk: lv for lv in landesverbaende for b in bezirke_je_lv[lv.pk]}

    # --- Vereine + Mitglieder ----------------------------------------------------------------
    vereine_je_bezirk: dict[int, list[Verein]] = {}
    mitglieder_je_verein: dict[int, list[Vereinsmitglied]] = {}
    mitglieds_nr = 0
    verein_nr = 0
    for bezirk in alle_bezirke:
        lv = lv_von_bezirk[bezirk.pk]
        prefix = f'{bund.region_kuerzel}{lv.region_kuerzel}{bezirk.region_kuerzel}'
        vereine_je_bezirk[bezirk.pk] = []
        for _ in range(N_VEREINE_PRO_BEZIRK):
            verein_nr += 1
            verein = Verein.objects.create(
                name=f'SV {rng.choice(ORTE)}{rng.choice(ORTE).lower()} {verein_nr}',
                identifier=f'{prefix}{verein_nr:03d}', region=bezirk,
                email=f'verein{verein_nr}@example.invalid',
            )
            vereine_je_bezirk[bezirk.pk].append(verein)
            batch = []
            for _m in range(MITGLIEDER_PRO_VEREIN):
                mitglieds_nr += 1
                batch.append(Vereinsmitglied(
                    vorname=rng.choice(VORNAMEN), nachname=rng.choice(NACHNAMEN),
                    nationalitaet='DE', mitgliedsnummer=f'P{mitglieds_nr:06d}', verein=verein,
                    beitrittsdatum=datetime.date(2010 + rng.randint(0, 14), 1, 1),
                    **mitglied_kwargs(rng),
                ))
            mitglieder_je_verein[verein.pk] = Vereinsmitglied.objects.bulk_create(batch)
    alle_vereine = [v for vs in vereine_je_bezirk.values() for v in vs]
    log(f'{len(alle_vereine)} Vereine, {mitglieds_nr} Mitglieder')

    # --- Benutzer ----------------------------------------------------------------------------
    admin = User.objects.create(username='perf-admin', password=pw_hash, is_staff=True, is_superuser=True)
    g_liga, g_sport = Group.objects.get(name='Ligaleiter'), Group.objects.get(name='Sportleiter')
    sportleiter = []
    for i, verein in enumerate(alle_vereine[:40]):
        u = User.objects.create(username=f'perf-sl-{i + 1}', password=pw_hash)
        u.groups.add(g_sport)
        verein.mitarbeiter.add(u)
        sportleiter.append(u)

    # --- Ligen (1 Bundesliga, 4 Landesligen, 20 Bezirksligen) -------------------------------------
    ligaleiter, liga_specs = [], []
    bundesliga = Liga.objects.create(name='Bundesliga', region=bund, disziplin=disziplin)
    liga_specs.append((bundesliga, alle_vereine))
    for lv in landesverbaende:
        landesliga = Liga.objects.create(
            name=f'Landesliga {lv.region_name}', region=lv, disziplin=disziplin,
            uebergeordnete_liga=bundesliga,
        )
        pool = [v for b in bezirke_je_lv[lv.pk] for v in vereine_je_bezirk[b.pk]]
        liga_specs.append((landesliga, pool))
        for bezirk in bezirke_je_lv[lv.pk]:
            liga_specs.append((
                Liga.objects.create(
                    name=f'Bezirksliga {bezirk.region_name}', region=bezirk, disziplin=disziplin,
                    uebergeordnete_liga=landesliga,
                ),
                vereine_je_bezirk[bezirk.pk],
            ))
    for i, (liga, _pool) in enumerate(liga_specs):
        u = User.objects.create(username=f'perf-lig-{i + 1}', password=pw_hash)
        u.groups.add(g_liga)
        liga.verantwortlicher = u
        liga.save(update_fields=['verantwortlicher'])
        ligaleiter.append(u)
    log(f'{len(liga_specs)} Ligen, {len(sportleiter) + len(ligaleiter) + 1} Benutzer')

    # --- Veranstaltungen, Mannschaften, Spielplan, Ergebnisse -----------------------------------
    stats = {'veranstaltungen': 0, 'mannschaften': 0, 'matches': 0, 'passen': 0}
    for liga, pool in liga_specs:
        for sj_offset in (0, 1):
            sportjahr = SPORTJAHR - sj_offset
            aktuell = sj_offset == 0
            veranstaltung = Veranstaltung.objects.create(
                name=f'{liga.name} {sportjahr}', sportjahr=sportjahr, liga=liga,
                meldedeadline=datetime.date(sportjahr, 8, 31), groesse=8,
                phase=Veranstaltung.Phase.LAUFEND if aktuell else Veranstaltung.Phase.ABGESCHLOSSEN,
            )
            stats['veranstaltungen'] += 1

            # 8 Mannschaften: zuerst eindeutige Vereine, bei zu kleinem Pool Zweitmannschaften
            vereine = rng.sample(pool, min(8, len(pool)))
            while len(vereine) < 8:
                vereine.append(rng.choice(pool))
            mannschaften, nummern = [], {}
            for pos, verein in enumerate(vereine, 1):
                nummern[verein.pk] = nummern.get(verein.pk, 0) + 1
                m = Mannschaft.objects.create(
                    verein=verein, sportjahr=sportjahr, nummer=nummern[verein.pk],
                    veranstaltung=veranstaltung, disziplin=disziplin, startposition=pos,
                )
                members = rng.sample(mitglieder_je_verein[verein.pk], MITGLIEDER_PRO_MANNSCHAFT)
                Mannschaftsmitglied.objects.bulk_create([
                    Mannschaftsmitglied(mannschaft=m, vereinsmitglied=vm, rueckennummer=n)
                    for n, vm in enumerate(members, 1)
                ])
                mannschaften.append(m)
            stats['mannschaften'] += len(mannschaften)
            mm_je_mannschaft = {
                m.pk: list(Mannschaftsmitglied.objects.filter(mannschaft=m).order_by('rueckennummer'))
                for m in mannschaften
            }

            gespielt = GESPIELTE_TAGE_AKTUELL if aktuell else TAGE
            for tag in range(1, TAGE + 1):
                wtag = Wettkampftag.objects.create(
                    veranstaltung=veranstaltung, tag=tag,
                    datum=datetime.date(sportjahr, 10, 1) + datetime.timedelta(days=28 * (tag - 1)),
                    ortsname=f'Halle {tag}', beginn='10:00', ausrichter=rng.choice(vereine),
                )
                pairs: dict[tuple, list[Match]] = {}
                # Wie create_spielplan: Pro Wettkampftag wird das komplette Template (7 Runden x 4 Begegnungen) gespielt.
                for nr, begegnung, home_pos, away_pos in _SPIELPLAN_8:
                    home_m, away_m = mannschaften[home_pos - 1], mannschaften[away_pos - 1]
                    scheibe = (begegnung - 1) * 2
                    pairs[(nr, begegnung)] = Match.objects.bulk_create([
                        Match(wettkampftag=wtag, nr=nr, begegnung=begegnung, mannschaft=home_m, scheibennummer=scheibe + 1),
                        Match(wettkampftag=wtag, nr=nr, begegnung=begegnung, mannschaft=away_m, scheibennummer=scheibe + 2),
                    ])
                    stats['matches'] += 2
                if tag > gespielt:
                    continue
                passen = []
                for (home, away) in pairs.values():
                    for match in (home, away):
                        schuetzen = rng.sample(mm_je_mannschaft[match.mannschaft_id], 3)
                        for mm in schuetzen:
                            staerke = rng.uniform(6.5, 9.2)
                            for satz in range(1, 6):
                                passen.append(Passe(
                                    match=match, mannschaftsmitglied=mm, lfd_nr=satz,
                                    ringzahl_pfeil1=max(0, min(10, round(rng.gauss(staerke, 1.4)))),
                                    ringzahl_pfeil2=max(0, min(10, round(rng.gauss(staerke, 1.4)))),
                                ))
                Passe.objects.bulk_create(passen)
                stats['passen'] += len(passen)
                for (home, away) in pairs.values():
                    # Scoring-Logik der App (nutzt Match.wettkampftag.veranstaltung.liga für den KO-Check)
                    home.wettkampftag = away.wettkampftag = wtag
                    wtag.veranstaltung = veranstaltung
                    veranstaltung.liga = liga
                    _calc_und_speichere_punkte(home, away)
    log(f'Spielbetrieb: {stats}')

    # --- Nachrichten (Admin <-> Ligaleiter, Threads) -------------------------------------------------
    nachrichten = []
    for u in ligaleiter:
        for k in range(12):
            nachrichten.append(Nachricht(
                sender=admin if k % 2 == 0 else u, empfaenger=u if k % 2 == 0 else admin,
                betreff=f'Perf-Nachricht {k}', text='Testnachricht für die Performance-Messung. ' * 4,
            ))
    Nachricht.objects.bulk_create(nachrichten)

    volumen = {
        'sportjahre': [SPORTJAHR, SPORTJAHR - 1], 'regionen': Region.objects.count(),
        'vereine': Verein.objects.count(), 'mitglieder': Vereinsmitglied.objects.count(),
        'ligen': Liga.objects.count(), **stats,
        'wettkampftage': Wettkampftag.objects.count(), 'benutzer': User.objects.count(),
        'nachrichten': Nachricht.objects.count(), 'dauer_sekunden': round(time.time() - start, 1),
    }
    os.makedirs('/perf/out', exist_ok=True)
    with open('/perf/out/data_volume.json', 'w') as fh:
        json.dump(volumen, fh, indent=2, ensure_ascii=False)
    log(f'Fertig: {json.dumps(volumen, ensure_ascii=False)}')


if __name__ == '__main__':
    main()
