"""Cache-Backend-Vergleich (Issue #100): LocMemCache vs. DatabaseCache vs. Redis.

Läuft IM App-Container (gleiche Limits wie die Perf-Umgebung):
    docker compose -f tools/perf/docker-compose.perf.yml exec app python /perf/measure_cache.py

Teil 1: get/set-Latenz je Backend und Payload-Größe (Median über 200 Wiederholungen).
Teil 2: Speicherbedarf eines vollständigen Caches der öffentlichen Antworten (Tabelle, Statistik
        Schnitte alle, Ergebnisse je Tag für ALLE Veranstaltungen) in Redis, gemessen über INFO memory.
Schreibt nur in Redis-DB 1 (Huey nutzt DB 0) und die Tabelle `django_cache`; räumt am Ende auf.
"""
import json
import os
import statistics
import sys
import time

sys.path.insert(0, '/app')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

import django  # noqa: E402

django.setup()

import redis  # noqa: E402
from django.core.cache.backends.db import DatabaseCache  # noqa: E402
from django.core.cache.backends.locmem import LocMemCache  # noqa: E402
from django.core.cache.backends.redis import RedisCache  # noqa: E402
from django.test import Client  # noqa: E402

from wettkampf.models import Veranstaltung, Wettkampftag  # noqa: E402

REPS = 200
GROESSEN = {'2 KB (Tabelle)': 2_400, '11 KB (Ergebnisse Tag)': 11_500, '172 KB (Mannschaften-Liste)': 172_000,
            '670 KB (Mitglieder-Liste)': 671_000}


def zeit_ms(fn) -> float:
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) * 1000


def teil1() -> list[dict]:
    backends = {
        'LocMemCache': LocMemCache('perf', {}),
        'DatabaseCache': DatabaseCache('django_cache', {}),
        'RedisCache': RedisCache('redis://redis:6379/1', {}),
    }
    ergebnisse = []
    for name, cache in backends.items():
        for label, size in GROESSEN.items():
            payload = b'x' * size
            sets = [zeit_ms(lambda: cache.set('perf:key', payload, 60)) for _ in range(REPS)]
            gets = [zeit_ms(lambda: cache.get('perf:key')) for _ in range(REPS)]
            r = {'backend': name, 'payload': label, 'set_ms': round(statistics.median(sets), 3),
                 'get_ms': round(statistics.median(gets), 3)}
            ergebnisse.append(r)
            print(f"{name:14} {label:28} set={r['set_ms']:>7}ms  get={r['get_ms']:>7}ms", flush=True)
        cache.delete('perf:key')
    return ergebnisse


def teil2() -> dict:
    r = redis.Redis(host='redis', port=6379, db=1)
    r.flushdb()
    vorher = r.info('memory')['used_memory']
    client = Client()
    summe, anzahl = 0, 0
    pipe = r.pipeline()
    urls = []
    for v in Veranstaltung.objects.filter(phase__in=[2, 3]):
        urls.append(f'/api/public/tabelle/{v.id}')
        urls.append(f'/api/public/statistik/schnitte/alle?veranstaltung_id={v.id}')
    for w in Wettkampftag.objects.filter(veranstaltung__phase__in=[2, 3]):
        urls.append(f'/api/public/ergebnisse/{w.id}')
    for url in urls:
        body = client.get(url, HTTP_HOST='localhost').content
        pipe.set(f'perf:{url}', body)
        summe += len(body)
        anzahl += 1
    pipe.execute()
    nachher = r.info('memory')['used_memory']
    ergebnis = {'eintraege': anzahl, 'nutzdaten_kb': round(summe / 1024), 'redis_zuwachs_kb': round((nachher - vorher) / 1024),
                'redis_gesamt_mb': round(nachher / 1024 / 1024, 1)}
    print(f'Voller öffentlicher Cache: {ergebnis}', flush=True)
    r.flushdb()
    return ergebnis


if __name__ == '__main__':
    out = {'latenz': teil1(), 'speicher': teil2()}
    os.makedirs('/perf/out', exist_ok=True)
    with open('/perf/out/cache.json', 'w') as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print('Gespeichert: /perf/out/cache.json')
