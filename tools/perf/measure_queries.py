"""Query-/Größen-/Zeitmessung je Endpoint (Issue #100).

Läuft IM App-Container (gleiche CPU-/RAM-Limits wie die Perf-Umgebung):
    docker compose -f tools/perf/docker-compose.perf.yml exec app python /perf/measure_queries.py

Pro Endpoint (und Rolle): 1 Kaltaufruf (erster Aufruf im Prozess), dann 5 Warmaufrufe. Erfasst
DB-Queries, DB-Zeit, Antwortgröße, Wandzeit (Median der Warmaufrufe) und den häufigsten
wiederholten SQL-Typ (N+1-Indikator). Ergebnis: /perf/out/queries.json und Markdown-Tabelle.
Nur lesende GET-Requests, keine Schreibzugriffe.
"""
import json
import os
import re
import statistics
import sys
import time
from collections import Counter

sys.path.insert(0, '/app')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402
from ninja_jwt.tokens import AccessToken  # noqa: E402

from vereinsverwaltung.models import Verein, Vereinsmitglied  # noqa: E402
from wettkampf.models import Liga, Mannschaft, Match, Veranstaltung, Wettkampftag  # noqa: E402

WARM_RUNS = 5
_NORMALIZE = [(re.compile(r"'[^']*'"), '?'), (re.compile(r'\b\d+\b'), '?'), (re.compile(r'\(\?(, ?\?)+\)'), '(?)')]


def normalisiere(sql: str) -> str:
    for pattern, repl in _NORMALIZE:
        sql = pattern.sub(repl, sql)
    return sql


def messen(client: Client, url: str, token: str | None) -> dict:
    headers = {'HTTP_AUTHORIZATION': f'Bearer {token}'} if token else {}
    headers['HTTP_HOST'] = 'localhost'

    start = time.perf_counter()
    with CaptureQueriesContext(connection):
        cold = client.get(url, **headers)
    kalt_ms = (time.perf_counter() - start) * 1000

    zeiten, queries_ctx, resp = [], None, cold
    for _ in range(WARM_RUNS):
        t0 = time.perf_counter()
        with CaptureQueriesContext(connection) as ctx:
            resp = client.get(url, **headers)
        zeiten.append((time.perf_counter() - t0) * 1000)
        queries_ctx = ctx

    sqls = [q['sql'] for q in queries_ctx.captured_queries]
    wiederholt = Counter(normalisiere(s) for s in sqls)
    top_sql, top_count = (wiederholt.most_common(1)[0] if wiederholt else ('', 0))
    return {
        'status': resp.status_code,
        'queries': len(sqls),
        'db_ms': round(sum(float(q['time']) for q in queries_ctx.captured_queries) * 1000, 1),
        'bytes': len(resp.content),
        'kalt_ms': round(kalt_ms, 1),
        'warm_ms_median': round(statistics.median(zeiten), 1),
        'max_gleiche_query': top_count,
        'top_wiederholte_query': top_sql[:140],
    }


def main() -> None:
    User = get_user_model()
    client = Client()
    tokens = {
        'anonym': None,
        'admin': str(AccessToken.for_user(User.objects.get(username='perf-admin'))),
        'ligaleiter': str(AccessToken.for_user(User.objects.get(username='perf-lig-6'))),
        'sportleiter': str(AccessToken.for_user(User.objects.get(username='perf-sl-1'))),
    }

    # Repräsentative Objekte: aktuelles Jahr (Phase Laufend, Tag 1-3 gespielt), Bundesliga = größter Pool
    v = Veranstaltung.objects.filter(phase=2, liga__name='Bundesliga').first()
    v_klein = Veranstaltung.objects.filter(phase=2, liga__name__startswith='Bezirksliga').first()
    liga = v.liga
    w = Wettkampftag.objects.get(veranstaltung=v, tag=2)
    m = Mannschaft.objects.filter(veranstaltung=v).first()
    ma = Match.objects.filter(wettkampftag=w, matchpunkte__isnull=False).first()
    verein = m.verein
    mitglied = Vereinsmitglied.objects.filter(verein=verein).first()

    public = [
        ('Ligen-Liste', '/api/public/ligen'),
        ('Liga-Detail', f'/api/public/ligen/{liga.id}'),
        ('Bracket', f'/api/public/ligen/{liga.id}/bracket'),
        ('Veranstaltungen', f'/api/public/veranstaltungen?liga_id={liga.id}'),
        ('Wettkampftage', f'/api/public/wettkampftage?veranstaltung_id={v.id}'),
        ('Tabelle', f'/api/public/tabelle/{v.id}'),
        ('Tabelle bis Tag 3', f'/api/public/tabelle/{v.id}?before_tag=3'),
        ('Mannschaften (Veranst.)', f'/api/public/mannschaften?veranstaltung_id={v.id}'),
        ('Statistik Schnitte', f'/api/public/statistik/schnitte?veranstaltung_id={v.id}&mannschaft_id={m.id}'),
        ('Statistik Schnitte alle', f'/api/public/statistik/schnitte/alle?veranstaltung_id={v.id}'),
        ('Statistik Pfeilwerte', f'/api/public/statistik/pfeilwerte?veranstaltung_id={v.id}&mannschaft_id={m.id}&wettkampftag_id={w.id}'),
        ('Match-Detail', f'/api/public/matches/{ma.id}'),
        ('Ergebnisse (Tag)', f'/api/public/ergebnisse/{w.id}'),
        ('Ergebnisliste Druckdaten', f'/api/public/wettkampftage/{w.id}/druckdaten/ergebnisliste'),
        ('Regionen', '/api/public/regionen'),
        ('Vereine-Liste', '/api/public/vereine'),
        ('Verein-Detail', f'/api/public/vereine/{verein.id}'),
        ('Verein Schützen-Schnitt', f'/api/public/vereine/{verein.id}/schuetzen-schnitt'),
        ('Verein Tabellenverlauf', f'/api/public/vereine/{verein.id}/tabellenverlauf'),
        ('Mannschaft-Detail', f'/api/public/mannschaften/{m.id}'),
        ('Schütze-Detail', f'/api/public/schuetzen/{mitglied.id}'),
        ('Homepage-Config', '/api/homepage/config'),
        ('Nächste Wettkampftage', '/api/homepage/naechste-wettkampftage'),
    ]
    listen = [
        ('Mitglieder-Liste', '/api/mitglieder'),
        ('Mannschaften-Liste', '/api/mannschaften'),
        ('Vereine-Liste', '/api/vereine'),
        ('Veranstaltungen-Liste', '/api/veranstaltungen'),
        ('Ligen-Liste', '/api/ligen'),
        ('Regionen-Liste', '/api/regionen'),
        ('Wettkampftage-Liste', '/api/wettkampftage'),
        ('Nachrichten-Liste', '/api/nachrichten'),
        ('Ungelesen-Anzahl', '/api/nachrichten/ungelesen-anzahl'),
        ('Mannschaft-Mitglieder', f'/api/mannschaften/{m.id}/mitglieder'),
        ('Einsatzübersicht', f'/api/veranstaltungen/{v.id}/einsatzuebersicht'),
    ]
    durchfuehrung = [
        ('Tabelle (Durchführung)', f'/api/veranstaltungen/{v.id}/tabelle'),
        ('Spielplan laden', f'/api/wettkampftage/{w.id}/spielplan'),
        ('Schusszettel laden', f'/api/schusszettel/{ma.id}'),
        ('Druckdaten Setzliste', f'/api/wettkampftage/{w.id}/druckdaten/setzliste'),
        ('Druckdaten Bogenkontrollliste', f'/api/wettkampftage/{w.id}/druckdaten/bogenkontrollliste'),
        ('Druckdaten Meldezettel', f'/api/wettkampftage/{w.id}/druckdaten/meldezettel'),
        ('Druckdaten Schusszettel', f'/api/wettkampftage/{w.id}/druckdaten/schusszettel'),
        ('Druckdaten Urkunde', f'/api/wettkampftage/{w.id}/druckdaten/urkunde'),
        ('Druckdaten Mannschaftsschild', f'/api/veranstaltungen/{v.id}/druckdaten/mannschaftsschild'),
        ('Druckdaten Rückennummern (Mannschaft)', f'/api/mannschaften/{m.id}/druckdaten/rueckennummern'),
        ('Druckdaten Lizenzen (Mannschaft)', f'/api/mannschaften/{m.id}/druckdaten/lizenzen'),
    ]

    ergebnisse = []

    def lauf(gruppe: str, rolle: str, eintraege: list[tuple[str, str]]) -> None:
        for name, url in eintraege:
            r = messen(client, url, tokens[rolle])
            ergebnisse.append({'gruppe': gruppe, 'rolle': rolle, 'name': name, 'url': url, **r})
            print(f"{gruppe:14} {rolle:11} {name:32} {r['status']} q={r['queries']:<4} "
                  f"db={r['db_ms']:<7} {r['bytes']:>8}B warm={r['warm_ms_median']:<7}ms "
                  f"dup={r['max_gleiche_query']}", flush=True)

    lauf('öffentlich', 'anonym', public)
    lauf('liste', 'admin', listen)
    lauf('liste', 'ligaleiter', listen)
    lauf('liste', 'sportleiter', listen)
    lauf('durchführung', 'admin', durchfuehrung)

    os.makedirs('/perf/out', exist_ok=True)
    meta = {
        'veranstaltung_gross': {'id': v.id, 'name': v.name}, 'veranstaltung_klein': {'id': v_klein.id, 'name': v_klein.name},
        'cache_backend': os.environ.get('CACHE_BACKEND'),
        'zaehler': {'vereine': Verein.objects.count(), 'ligen': Liga.objects.count(),
                    'matches': Match.objects.count()},
    }
    with open('/perf/out/queries.json', 'w') as fh:
        json.dump({'meta': meta, 'ergebnisse': ergebnisse}, fh, indent=2, ensure_ascii=False)
    print('\nGespeichert: /perf/out/queries.json')


if __name__ == '__main__':
    main()
