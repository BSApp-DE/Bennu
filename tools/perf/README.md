# Performance-Messung (Issue #100)

Reproduzierbare Messumgebung für die Analyse in [`docs/performance-analyse.md`](../../docs/performance-analyse.md).
Enthält **keinen Produktivcode**; liegt bewusst außerhalb von `backend/` (Coverage-Messung `--source=.` bleibt unberührt)
und steht in `.dockerignore`, damit es nicht in die Produktions-Images gelangt.

Alle Passwörter und Schlüssel in den Dateien sind Wegwerf-Werte der lokalen Messumgebung.
**Niemals gegen eine echte Datenbank ausführen.**

## Voraussetzungen
Docker mit Compose. Erster Build dauert einige Minuten (Python-Abhängigkeiten).

## Ablauf

```bash
# 1. Stack starten (App 0,6 CPU/512 MB, Postgres 0,3 CPU/384 MB, Redis 0,1 CPU/64 MB; App auf 127.0.0.1:8010)
docker compose -f tools/perf/docker-compose.perf.yml up -d --build

# 2. Testdaten erzeugen (ca. 1 Minute; bricht ab, wenn schon Ligen existieren)
docker compose -f tools/perf/docker-compose.perf.yml exec app python /perf/generate_data.py

# 3. Messen
docker compose -f tools/perf/docker-compose.perf.yml exec app python /perf/measure_queries.py   # Queries/Größe/Zeit je Endpoint
python3 tools/perf/measure_http.py                                                               # Last über Gunicorn (Host)
docker compose -f tools/perf/docker-compose.perf.yml exec app python /perf/measure_cache.py      # LocMem vs. DatabaseCache vs. Redis

# 4. Aufräumen (löscht alle Daten)
docker compose -f tools/perf/docker-compose.perf.yml down -v
```

Ergebnisse landen als JSON in `tools/perf/out/` (nicht versioniert).

## Varianten
- **Redis als Cache:** vor `up` setzen
  `PERF_CACHE_BACKEND=django.core.cache.backends.redis.RedisCache PERF_CACHE_LOCATION=redis://redis:6379/1`
  (Standard ist wie in Prod `DatabaseCache`).
- **Persistente DB-Verbindungen (Issue #101):** Seit #101 gilt in `settings.py` der Default
  `DB_CONN_MAX_AGE=60`; die Perf-Umgebung übernimmt ihn. Für den Vergleich mit dem alten Verhalten
  entweder den ganzen Stack mit `PERF_DB_CONN_MAX_AGE=0 docker compose ... up -d` starten oder eine
  zweite Gunicorn-Instanz im Container (Port 8001) mit `DB_CONN_MAX_AGE=0` danebenstellen:
  `docker compose -f tools/perf/docker-compose.perf.yml exec -d -e DB_CONN_MAX_AGE=0 app sh -c 'gunicorn backend.wsgi:application --bind 0.0.0.0:8001 --workers 2'`
  und im Container gegen 8000 (neu) und 8001 (alt) messen. Achtung: zwei Instanzen teilen sich das
  RAM-Limit des Containers.
- **`perf_settings.py`:** Frühere Gegenprobe (setzte nur `CONN_MAX_AGE=60`, als der Default noch 0 war).
  Bleibt als Referenz für den ursprünglichen Vorher/Nachher-Vergleich in `docs/performance-analyse.md`
  (3.5) erhalten, wird für neue Messungen nicht mehr gebraucht.

## Hinweise
- Zeiten gelten für die CPU-Quote des Containers (Worst Case: beide Prod-Stacks ausgelastet). Absolute Werte nur relativ
  vorher/nachher vergleichen; Query-Anzahl und Antwortgröße sind maschinenunabhängig.
- `generate_data.py` erkennt automatisch, ob das Modell `geburtsdatum` oder (nach Issue #91) `geburtsjahr` verwendet.
- Nicht abgedeckt: KO-Ligen/Bracket, Frontend, Huey-Backup-Worker.
