# Performance-Analyse (Issue #100, Ursprung #89)

Stand: 2026-10-05 · Reine Analyse, am Produktivverhalten wurde nichts geändert (nur `docs/`, `tools/perf/`, `.dockerignore`).
Reproduzierbar mit den Skripten unter [`tools/perf/`](../tools/perf/README.md).

## 1. Ergebnis in Kürze

| # | Maßnahme | Wirkung (gemessen) | Aufwand |
|---|---|---|---|
| **P1** | **Persistente DB-Verbindungen** (`CONN_MAX_AGE`, eine Zeile in `settings.py`) — **umgesetzt in Issue #101** (siehe 3.6) | Leichte Anfragen 18–23 ms → 2–3 ms, Durchsatz 24 → 130–265 req/s; Statistik-Endpoint 100 → 22 ms | **S** |
| **P2** | **N+1-Queries in vier Admin-Listen beseitigen** (Vereine, Mannschaften, Veranstaltungen, Ligen) + Wettkampftage-Zählung | Vereine/Mannschaften 282 → ca. 3 Queries; Mannschaften-Liste 780 ms → Schätzung < 80 ms | **M** |
| **P3** | **Cache für öffentliche Berechnungen** (Tabelle, Statistik, Ergebnisse, Tabellenverlauf) mit Invalidierung beim Speichern von Ergebnissen | Tabelle 70–95 ms → Schätzung 3–5 ms; Tabellenverlauf 380 ms → Schätzung 3–5 ms | **L** |
| **P4** | **Tabellenverlauf berechnen ohne N-fache Tabellen-Neuberechnung** — **umgesetzt in Issue #103** (siehe 3.7) | 77 Queries / 380–485 ms, wächst mit Anzahl Tage und Saisons | **M** |
| **P5** | **Pagination + Server-Suche** für Mitglieder (671 KB) und Nachrichten (139 KB); Wettkampftage-Liste und Spielplan nur mit Filter laden | Antwortgröße steigt linear mit Datenbestand | **M** |
| P6 | Indizes: kein Handlungsbedarf (alle FKs indiziert, keine Seq-Scans auf großen Tabellen) | – | – |

**Wichtigste Aussagen**

1. Die App ist unter Last **CPU-gebunden, nicht DB-gebunden**: Der Durchsatz bleibt bei 1, 2 und 4 parallelen Nutzern gleich, die Latenz wächst linear. Jede gesparte CPU-Millisekunde pro Request zählt direkt.
2. **Größter Hebel mit kleinstem Aufwand ist P1.** Ohne `CONN_MAX_AGE` öffnet Django pro Request eine neue Postgres-Verbindung (SCRAM-Anmeldung), das kostet ca. 9–10 ms CPU je Request – bei einer Ligen-Liste 80 % der gesamten Zeit.
3. **Redis lohnt sich erst nach P1 + P2, dann aber ohne neue Infrastruktur:** Redis läuft im Prod-Compose bereits (Huey-Broker). Ein vollständiger Cache aller öffentlichen Antworten belegt nur ca. 3,7 MB.
4. Der Datenbestand der Messung entspricht dem erwarteten Ausbau (25 Ligen, 50 Veranstaltungen, 168 000 Pfeil-Passen). Beim Wachstum (weitere Saisons) verschlechtern sich besonders P3/P4/P5.

## 2. Methodik und Messumgebung

**Produktionsannahme (laut Auftraggeber):** Ein Server mit 2 CPU / 2 GB RAM hostet **zwei getrennte Stacks** (je App, Postgres 17, Redis, Huey-Worker). Pro Stack bleiben rechnerisch ca. 1 CPU / 1 GB für alles zusammen.

**Perf-Stack** (`tools/perf/docker-compose.perf.yml`, ein Stack, Images wie Prod: `python:3.14-slim`, `postgres:17-alpine`, `redis:7-alpine`, gleiche `requirements.txt`, Gunicorn `--workers 2 --timeout 30` wie in `entrypoint.sh`):

| Container | CPU-Limit | RAM-Limit | Leerlauf-RAM |
|---|---|---|---|
| App (2 Gunicorn-Worker) | 0,6 | 512 MB | 158 MiB |
| Postgres | 0,3 | 384 MB | 61 MiB |
| Redis | 0,1 | 64 MB | 14 MiB |
| Huey-Worker | nicht mitgemessen (Leerlauf, ca. 100 MB Reserve einplanen) | | |

CPU-Limits sind Obergrenzen (CFS-Quota): Ist der andere Stack im Leerlauf, ist Prod schneller; sind beide ausgelastet, entspricht die Messung dem Worst Case. **Absolute Zeiten daher nur relativ (vorher/nachher) bewerten.**

**Testdaten** (`tools/perf/generate_data.py`, deterministisch, Seed 42, Datenbank PostgreSQL – nicht SQLite wie in der Entwicklung):

| Entität | Anzahl |
|---|---|
| Regionen (Bund → 4 Landesverbände → 20 Bezirke) | 25 |
| Ligen (1 Bundesliga, 4 Landesligen, 20 Bezirksligen, je 8 Mannschaften) | 25 |
| Veranstaltungen (aktuelles Sportjahr 2025 „Laufend", Vorjahr „Abgeschlossen") | 50 |
| Vereine / Vereinsmitglieder | 140 / 2 520 |
| Mannschaften (je 6 Mitglieder) | 400 |
| Wettkampftage (5 je Veranstaltung, je 28 Begegnungen) | 250 |
| Matches / Passen (Pfeilwerte) | 14 000 / 168 000 |
| Benutzer (Admin, 25 Ligaleiter, 40 Sportleiter) / Nachrichten | 66 / 300 |

Aktuelles Sportjahr: Tag 1–3 mit Ergebnissen, Tag 4–5 nur Spielplan; Vorjahr komplett gespielt. Punkte wurden über die echte Scoring-Logik (`_calc_und_speichere_punkte`) berechnet.

**Messungen**
- `measure_queries.py` (im Container): Queries, DB-Zeit, Antwortgröße, Wandzeit (Median von 5 Warmaufrufen), wiederholter SQL-Typ als N+1-Indikator. Rollen: anonym, Admin, Ligaleiter, Sportleiter.
- `measure_http.py` (Host → Gunicorn): Durchsatz und Latenz bei 1/4/8 Parallelität, Spitzenverbrauch der Container.
- `measure_cache.py` (im Container): Latenz von `LocMemCache`, `DatabaseCache`, `RedisCache` und Speicherbedarf eines vollständigen öffentlichen Caches.
- Zusatz-Gegenprobe für P1 mit `tools/perf/perf_settings.py` (nur `CONN_MAX_AGE=60`, Produktivcode unverändert).

**Grenzen:** generierte statt echter Daten (realistische Verteilung, aber keine echten Spielverläufe); KO-Ligen/Bracket nicht erzeugt (Bracket antwortet für Satzsystem-Ligen mit 409); das Frontend (Bundle, Rendering) und der Huey-Backup-Worker wurden nicht gemessen; Messzeiten schwanken, weil der Container Ressourcen mit dem Entwicklungsrechner teilt. Zahlen mit „Schätzung" sind abgeleitet, nicht gemessen.

## 3. Messergebnisse

Spalten: **Q** = DB-Queries, **dup** = häufigste identische Query (N+1-Indikator), **KB** = Antwortgröße, **ms** = Median warm im Prozess (ohne Netzwerk).

### 3.1 Öffentliche Endpoints (ohne Login)

| Endpoint | Q | dup | KB | ms |
|---|---|---|---|---|
| Ligen-Liste | 1 | 1 | 3,7 | 2,7 |
| Liga-Detail | 5 | 1 | 1,1 | 5,3 |
| Veranstaltungen / Wettkampftage / Mannschaften (je Liga bzw. Veranstaltung) | 1–2 | 1 | < 0,4 | 1–5 |
| **Tabelle** (Bundesliga) | 6 | 1 | 2,4 | **96** |
| Tabelle bis Tag 3 | 6 | 1 | 2,4 | 105 |
| **Statistik Schnitte** (Mannschaft) | 4 | 1 | 0,8 | 104 |
| **Statistik Schnitte alle** | 3 | 1 | 7,4 | 89 |
| **Statistik Pfeilwerte** | 4 | 1 | 5,3 | 107 |
| Match-Detail | 4 | 2 | 2,0 | 87 |
| Ergebnisse (Tag) | 3 | 1 | 11,2 | 20 |
| Ergebnisliste Druckdaten | 12 | 2 | 4,9 | 63 |
| Regionen / Vereine-Liste | 1 | 1 | 2,8 / 13,3 | 2 / 5 |
| Verein-Detail / Schützen-Schnitt | 4 / 2 | 1 | 0,7 / 1,7 | 6 / 20 |
| **Verein Tabellenverlauf** | **77** | **14** | 0,7 | **485** |
| Mannschaft-/Schütze-Detail, Homepage | 1–3 | 1 | < 1 | 1–4 |

### 3.2 Verwaltungslisten (angemeldete Nutzer)

| Endpoint | Rolle | Q | dup | KB | ms |
|---|---|---|---|---|---|
| **Mannschaften-Liste** | Admin | **282** | **280** | 168 | **754** |
| **Vereine-Liste** | Admin | **282** | **280** | 35 | **182** |
| Veranstaltungen-Liste | Admin | 28 | 25 | 7,7 | 26 |
| Ligen-Liste | Admin | 28 | 25 | 9,8 | 17 |
| **Mitglieder-Liste** | Admin | 2 | 1 | **656** | 108 |
| Wettkampftage-Liste | Admin | 2 | 1 | 93 | 105 (DB 70) |
| Nachrichten-Liste | Admin | 2 | 1 | 136 | 24 |
| Einsatzübersicht | Admin | 5 | 1 | 18,5 | 76 |
| Mannschaften-/Vereine-Liste | Ligaleiter (Bezirk) | 21 | 14 | 9 / 1,8 | 57 / 14 |
| Veranstaltungen-/Ligen-Liste | Sportleiter | 30 | 25 | 7,7 / 9,8 | 46 / 29 |
| Übrige Listen | alle Rollen | 2–8 | ≤ 2 | < 6 | < 20 |

Die Rollen-Scopes begrenzen Antwortgröße und Zeit stark (Ligaleiter/Sportleiter sehen nur ihren Ausschnitt). **Der Admin sieht den ungefilterten Gesamtbestand und ist damit der Worst Case.** Die Einsatzübersicht liefert für den Ligaleiter einer fremden Liga korrekt 403 (Scoping, kein Fehler).

### 3.3 Wettkampftag-Durchführung (Admin)

| Endpoint | Q | KB | ms |
|---|---|---|---|
| Tabelle (Durchführung) | 7 | 2,4 | 54 |
| Spielplan laden (1 Tag, 56 Matches) | 6 | 169 | 66 |
| Schusszettel laden | 6 | 6,0 | 8 |
| Druckdaten Setzliste / Bogenkontrolle / Meldezettel / Schusszettel / Urkunde | 8–11 | 2,5–62 | 25–39 |
| Druckdaten Mannschaftsschild / Rückennummern / Lizenzen | 5–6 | 0,7–3,5 | 5–8 |

Die Durchführung ist unkritisch: überwiegend konstant viele Queries, Antwortzeiten < 70 ms. Die Spielplan-Antwort (169 KB) ist wegen der eingebetteten Pfeilwerte groß, wird aber nur einmal je Seitenaufruf geladen.

### 3.4 Last über Gunicorn (Perf-Stack, 40 Requests je Lauf)

| Endpoint | 1 parallel | 4 parallel | 8 parallel | App-CPU |
|---|---|---|---|---|
| Tabelle (öffentlich) | 12,0 req/s · p50 87 ms | 11,1 · 379 ms | 11,1 · 708 ms | 55–60 % (Limit 60 %) |
| Statistik Schnitte alle | 10,5 · 97 ms | 10,5 · 396 ms | 10,8 · 704 ms | 13–16 % |
| Ergebnisse (Tag 2) | 16,9 · 65 ms | 17,0 · 218 ms | 16,4 · 499 ms | 40–46 % |
| **Verein Tabellenverlauf** | 2,6 · 376 ms | 2,4 · 1,65 s | 2,5 · 3,1 s | 61 % |
| Ligen-Liste (öffentlich) | 25,8 · 23 ms | 26,0 · 185 ms | 26,0 · 312 ms | 16–19 % |
| **Mannschaften-Liste (Admin)** | 1,3 · 783 ms | 1,2 · 3,4 s | 1,2 · 6,6 s | 61–63 % |
| Mitglieder-Liste (Admin) | 7,4 · 113 ms | 7,1 · 513 ms | 7,2 · 1,1 s | 60 % |
| Vereine-Liste (Admin) | 5,0 · 201 ms | 4,5 · 903 ms | 4,6 · 1,7 s | 60–62 % |

RAM-Spitzen unter dieser Last: App 251 MB (2 Worker), Postgres 105 MB, Redis 18 MB, zusammen ca. 375 MB. Das passt in das 1-GB-Budget je Stack, auch mit Reserve für den Huey-Worker.

**Lesart:** Der Durchsatz skaliert nicht mit der Parallelität; die Latenz wächst proportional. Das ist das Muster einer ausgeschöpften CPU-Quote. Bei einem Wettkampftag-Ansturm auf eine öffentliche Tabelle (z. B. 30 Zuschauer gleichzeitig) liegen die Antwortzeiten dadurch bei mehreren Sekunden.

### 3.5 Gegenprobe P1: persistente DB-Verbindungen

Ohne `CONN_MAX_AGE` (Django-Default 0) baut jeder Request eine neue Postgres-Verbindung mit SCRAM-Anmeldung auf. Gemessen im Container (Median bzw. req/s):

| Endpoint | `CONN_MAX_AGE=0` (heute) | `CONN_MAX_AGE=60` |
|---|---|---|
| Regionen (öffentlich) | 17,7 ms · 10,8 ms CPU | **2,0 ms · 2,1 ms CPU** |
| Ligen-Liste (öffentlich), 1 / 4 parallel | 24 / 24 req/s | **144 / 265 req/s** |
| Tabelle (öffentlich), 1 parallel | 9,8 req/s · p50 94 ms | 13,2 req/s · p50 73 ms |
| Statistik alle, 1 parallel | 10,1 req/s · p50 99 ms | **22,5 req/s · p50 23 ms** |
| Mannschaften-Liste (Admin) / Tabellenverlauf | 1,3 / 1,7 req/s | 1,3 / 1,8 req/s (CPU-gebunden, hier hilft P2/P4) |

Gunicorn läuft mit synchronen Workern (2 pro App-Container, also nur 2 dauerhaft offene Postgres-Verbindungen je Stack), deshalb ist `CONN_MAX_AGE` risikoarm. `CONN_HEALTH_CHECKS=True` fängt serverseitig geschlossene Verbindungen ab. Hinweis: Die Django-Testsuite ist davon nicht betroffen.

### 3.6 Nachmessung nach Issue #101 (umgesetzt)

Seit Issue #101 setzt `settings.py` im PostgreSQL-Zweig `CONN_MAX_AGE = 60` (per `DB_CONN_MAX_AGE` änderbar, `0` = altes Verhalten) und `CONN_HEALTH_CHECKS = True`. Gemessen im Perf-Stack mit den **echten** Settings (kein `perf_settings.py` mehr nötig): Die Standard-Instanz (Port 8000) nutzt den neuen Default 60, eine zweite Gunicorn-Instanz im selben Container (Port 8001) wurde mit `DB_CONN_MAX_AGE=0` gestartet. Gleiche Methode, gleiche Daten und gleiche CPU-Quote wie in 3.5, jeweils neue Verbindung je Request (40 Requests je Lauf); Werte als req/s · p50:

| Endpoint | Parallel | `DB_CONN_MAX_AGE=0` (altes Verhalten) | `60` (neuer Default) |
|---|---|---|---|
| Ligen-Liste (öffentlich) | 1 | 23,0 · 22,7 ms | **147,8 · 3,9 ms** |
| | 4 | 25,1 · 183 ms | **127,8 · 12,4 ms** |
| Tabelle (öffentlich, Bundesliga 2025) | 1 | 11,0 · 90 ms | **17,6 · 60 ms** |
| | 4 | 11,1 · 328 ms | **16,9 · 203 ms** |
| Statistik Schnitte alle (öffentlich) | 1 | 11,6 · 94 ms | **23,6 · 20 ms** |
| | 4 | 10,3 · 395 ms | **26,5 · 116 ms** |
| Ergebnisse eines Tages (öffentlich) | 1 | 15,8 · 61 ms | **45,7 · 16 ms** |
| | 4 | 16,4 · 211 ms | **37,8 · 93 ms** |
| Mannschaften-Liste (Admin) | 1 | 1,3 · 809 ms | 1,3 · 785 ms |
| Verein Tabellenverlauf | 1 / 4 | 2,5 · 384 ms / 2,3 · 1 605 ms | 2,6 · 352 ms / 2,7 · 1 501 ms |

Lesart: Alle Endpoints mit geringer eigener Rechenzeit profitieren stark (Ligen-Liste 6-fach, Statistik und Ergebnisse 2- bis 3-fach). Die rechenlastigen Endpoints (Mannschaften-Liste mit 282 Queries, Tabellenverlauf) ändern sich kaum, denn dort dominiert die Anwendungslogik; sie sind Ziel von #102 und #103. Zur Gegenkontrolle lief zusätzlich `tools/perf/measure_http.py` gegen den Standard-Stack: Ligen-Liste 210 bis 284 req/s bei p50 4 bis 15 ms (vorher 26 req/s, p50 23 bis 312 ms); die übrigen Werte dieses Laufs sind wegen anderer Veranstaltungs-IDs und des `docker stats`-Samplers nicht direkt mit 3.4 vergleichbar.

**Backup/Restore (geprüft):** Gegen PostgreSQL 17 hielt ein zweiter Prozess wie ein Gunicorn-Worker eine untätige persistente Verbindung (Zustand `idle`, nicht in einer Transaktion), während `create_backup` und `restore_backup` (Methode `dumpdata`: `flush` + `loaddata`) liefen. Der Restore lief ohne Blockade durch, der Datenstand stimmte (nach dem Backup angelegte Daten verschwanden), und die offene Verbindung blieb dieselbe, nutzbar und sah die wiederhergestellten Daten. Die `pg_restore`-Variante ist im Produktions-Image mangels `postgresql-client` nicht nutzbar.

**Grenzen:** Die zwei Gunicorn-Instanzen teilen sich das 512-MB-Limit des App-Containers (Speicher zeitweise am Limit, kein OOM-Kill); ein Messpunkt (Tabellenverlauf, 4 parallel) wurde deshalb einmal wiederholt. Absolute Zeiten wie immer nur relativ bewerten.

### 3.7 Nachmessung nach Issue #103 (umgesetzt)

`_get_tabelle` besteht seit Issue #103 aus `_lade_tabellen_daten` (Datenbank) und `_berechne_tabelle` (reine Berechnung, keine Queries); `_get_tabelle` ist ein dünner Wrapper mit unverändertem Ergebnis, alle anderen Aufrufer sind unberührt. Der Tabellenverlauf lädt je Veranstaltung Matches und Passen **einmal** und berechnet den Stand nach jedem Wettkampftag im Speicher; die Wettkampftage aller Veranstaltungen kommen in einer Query. Erwartete Queries: `4 + 5 × Saisons`.

Gemessen im Perf-Stack (gleiche Daten und CPU-Quote wie 3.1 bis 3.6), alter und neuer Algorithmus nacheinander im selben Container (Median von 7 Läufen, in-process, warm):

| Verein (Saisons) | alt (Schleife mit `_get_tabelle` je Tag) | neu | Faktor |
|---|---|---|---|
| Verein 1 (2) | 44 Queries · 316 ms | **14 Queries · 133 ms** | 2,4 |
| Verein 50 (2) | 44 Queries · 336 ms | **14 Queries · 155 ms** | 2,2 |
| Verein 120 (4) | 96 Queries · 842 ms | **24 Queries · 305 ms** | 2,8 |

**Äquivalenz auf den Perf-Daten:** Für alle 140 Vereine liefern alte und neue Berechnung exakt dieselbe Antwort (0 Abweichungen). Zusätzlich stellt `wettkampf/tests/test_tabellenverlauf.py` die Gleichheit mit einer Referenzimplementierung des früheren Endpoints für 4er-, 6er- und 8er-Ligen mit Gleichständen, Vorteil, Zweitmannschaften und mehreren Saisons sicher.

**Durchsatz über Gunicorn** (neue Verbindung je Request, Verein 1): 7,8 req/s bei p50 114 ms (1 parallel), 7,4 req/s bei p50 499 ms (4 parallel). Zum Vergleich 3.5 (vor #101 und #103): 2,5 req/s bei p50 384 ms (1 parallel) und 2,3 req/s bei p50 1 605 ms (4 parallel), das ist ungefähr eine Verdreifachung des Durchsatzes. Die verbleibende Zeit ist Python-Rechenarbeit: je Wettkampftag wird die Tabelle neu gerechnet (nur ohne erneutes Laden). Eine inkrementelle Berechnung wäre ein weiterer Schritt; sinnvoller ist der Cache aus Issue #104, der den Endpoint bei Wiederholung auf wenige Millisekunden bringt.

## 4. Befunde im Detail

### P1 – Persistente DB-Verbindungen (Hoch, Aufwand S) — umgesetzt (Issue #101)
`settings.py` setzt für `DATABASES` kein `CONN_MAX_AGE`. Messung siehe 3.5. Empfehlung: `CONN_MAX_AGE` (z. B. 60 s) und `CONN_HEALTH_CHECKS=True` per Env konfigurierbar. Danach alle weiteren Messungen wiederholen, weil sich die Rangfolge verschiebt.

### P2 – N+1 in Admin-Listen (Hoch, Aufwand M)
Ursachen im Code:

| Endpoint | Ursache | Lösung |
|---|---|---|
| `GET /api/vereine` (282 Q) | `_verein_to_dict` → `region.get_volles_kuerzel()` läuft pro Verein die Region-Eltern-Kette per Query ab (`vereinsverwaltung/api.py:65`, `models.py` `get_volles_kuerzel`) | Regionen einmal laden (kleines Dict) und das Kürzel im Speicher bilden, oder `kuerzel_volles` auf `Region` vorberechnen |
| `GET /api/mannschaften` (282 Q) | `_nummer_doppelt_ids(verein_id, sportjahr)` macht pro (Verein, Sportjahr) eine Query (`wettkampf/api/mannschaft.py:97,208`) | Duplikat-Nummern in Python aus der bereits geladenen Liste `teams` berechnen (Gruppieren nach Verein/Sportjahr/Disziplin) |
| `GET /api/veranstaltungen` (28 Q) | `_veranstaltung_out` fragt `standard_vorlagen` pro Zeile (`wettkampf/api/veranstaltung.py:73`) | `prefetch_related('standard_vorlagen__vorlage')` |
| `GET /api/ligen` (28 Q) | `Veranstaltung.objects.filter(liga=l).exists()` pro Zeile (`wettkampf/api/liga.py:54`) | `annotate(hat_veranstaltungen=Exists(...))` |
| `GET /api/wettkampftage` (DB 70 ms) | Zwei `Count('matches', distinct=True)` über denselben Join mit 14 000 Matches (`wettkampf/api/wettkampftag.py:62`) | Zwei Subquery-Zählungen: **gemessen 87 ms → 22 ms** für dieselben 250 Zeilen |

Zielwerte (Schätzung): jeweils 3–6 Queries statt 28–282. Regressionsschutz über `assertNumQueries` in neuen Tests.

### P3 – Cache für öffentliche Berechnungen (Hoch, Aufwand L)
Teure, selten ändernde, öffentlich abrufbare Antworten: Tabelle (96 ms), Statistik Schnitte/alle/Pfeilwerte (89–107 ms), Match-Detail (87 ms), Ergebnisliste-Druckdaten (63 ms), Tabellenverlauf (485 ms), Ergebnisse (20 ms). Sie ändern sich nur, wenn Ergebnisse gespeichert werden. Bewertung und Empfehlung siehe Abschnitt 5.

### P4 – Tabellenverlauf (Mittel, Aufwand M) — umgesetzt (Issue #103)
`get_verein_tabellenverlauf` ruft für jeden Wettkampftag mit Ergebnissen und für jede Saison der Vereins-Mannschaften `_get_tabelle(va, before_tag=wt.tag + 1)` auf (`wettkampf/public_api.py:950`). Jede Tabelle lädt alle Matches und Passen der Veranstaltung erneut. Aufwand wächst mit Tagen × Saisons × Spielvolumen (hier: 77 Queries, 485 ms bei 2 Saisons; bei 10 Saisons Schätzung ca. das Fünffache). Besser: Matches einer Veranstaltung einmal laden und die Tagesstände inkrementell berechnen. Alternativ nur als Cache (P3) lösen, wenn eine Umstellung der Berechnung zu riskant ist (Tie-Breaker-Logik in `_get_tabelle`).

### P5 – Pagination und Antwortgrößen (Mittel, Aufwand M)
Siehe Abschnitt 6.

### P6 – Indizes (kein Handlungsbedarf)
Alle Fremdschlüssel sind indiziert, `Match` und `Passe` haben zusätzlich ihre Unique-Constraints. Die Postgres-Statistik nach der Messung zeigt Index-Scans für die großen Tabellen (`wettkampf_passe`: 186 480 Index-Scans, `wettkampf_match`: 233 294). Seq-Scans treten nur bei kleinen Tabellen (`mannschaftsmitglied` 2 400 Zeilen, `vereinsmitglied` 2 520 Zeilen) auf, wo sie billiger sind als ein Index. Gegenprobe: Nach `pg_stat_reset()` verursacht keiner der gemessenen öffentlichen oder Durchführungs-Endpoints einen Seq-Scan auf `wettkampf_passe` (die 53 Scans der ersten Statistik stammen vom Datengenerator). Es ist kein zusätzlicher Index nötig.

## 5. Redis-Bewertung

### 5.1 Ist-Zustand
- **Redis läuft in Prod bereits** (`docker-compose.yml`: `redis:7-alpine`, AOF aktiv) als Broker für den Huey-Worker (`REDIS_URL`, DB 0). Der Django-Cache nutzt dagegen `DatabaseCache` (Tabelle `django_cache`); im Entwicklungs- und Schulungsbetrieb `LocMemCache`.
- Der Cache hält ausschließlich sicherheitsrelevante Kurzzeitdaten: Login-/MFA-Rate-Limits, MFA-Token, Captcha-Einmalnutzung (`accounts/api.py`, `accounts/captcha.py`, `wettkampf/extern_api.py`). **Fachdaten werden nirgends gecacht.**

### 5.2 Messwerte (im Container, Median von 200 Wiederholungen)

| Payload | LocMemCache set / get | DatabaseCache set / get | RedisCache set / get |
|---|---|---|---|
| 2 KB (Tabelle) | 0,004 / 0,004 ms | 0,83 / 0,28 ms | 0,23 / 0,30 ms |
| 11 KB (Ergebnisse) | 0,004 / 0,004 ms | 1,39 / 0,45 ms | 0,37 / 0,31 ms |
| 172 KB (Mannschaften-Liste) | 0,014 / 0,013 ms | 5,15 / 1,15 ms | 0,50 / 0,47 ms |
| 670 KB (Mitglieder-Liste) | 0,34 / 0,05 ms | 13,05 / 3,57 ms | 0,68 / 1,06 ms |

Speicherbedarf eines **vollständigen Caches aller öffentlichen Antworten** (350 Einträge: Tabelle + Statistik alle je Veranstaltung, Ergebnisse je Wettkampftag): 3,3 MB Nutzdaten, 3,7 MB in Redis (gesamt 4,8 MB). Redis-Leerlauf: 14 MiB im Container.

### 5.3 Vergleich und Empfehlung

| Kriterium | LocMemCache | DatabaseCache | Redis |
|---|---|---|---|
| Geteilt zwischen den 2 Gunicorn-Workern | **nein** (pro Prozess) | ja | ja |
| Zusätzliche Infrastruktur | keine | keine | **keine** (läuft schon) |
| Zusatzlast | keine | 1 DB-Query je Zugriff, Schreiben 1–13 ms | ca. 5–15 MB RAM |
| Geeignet für Rate-Limit/MFA/Captcha | nein bei >1 Worker | ja (heute im Einsatz) | ja |
| Geeignet für abgeleitete Fachdaten | nur mit Inkonsistenz-Risiko | möglich, aber belastet die DB | **ja** |

Die zwei Stacks teilen sich keinen Cache (je Stack ein eigenes Redis) – das ist gewollt und vermeidet Kopplung. Eine gemeinsame Redis-Instanz für beide Stacks wird nicht empfohlen.

**Empfehlung:**
1. **Erst P1 und P2**, dann messen. Sie bringen ohne Cache-Komplexität den größten Teil des Gewinns.
2. **Redis als zweiten Cache-Alias für abgeleitete Fachdaten** (z. B. `CACHES['daten']`, `redis://redis:6379/1`), **nicht** als Ersatz für den `default`-Cache. Der `default` (DatabaseCache) bleibt für Rate-Limit/MFA/Captcha, damit Eviction keine Sicherheitsdaten verdrängt.
3. **Redis-Konfiguration** im Compose-Service: `--maxmemory 96mb`, `--maxmemory-policy volatile-lru` (verdrängt nur Keys mit TTL, Huey-Queue-Schlüssel ohne TTL bleiben unberührt) und für Cache-Schlüssel **immer** eine TTL setzen. Speicherbudget Redis damit ca. 14 MB Grundlast + bis 96 MB, deutlich unter dem Budget je Stack.
4. **Invalidierung:** Schlüssel enthalten eine Versionsnummer je Veranstaltung (`daten:v{veranstaltung_id}:{version}:…`). Beim Speichern von Ergebnissen wird nur die Versionsnummer per `cache.incr` erhöht; alte Einträge laufen über die TTL aus. Auslöser (Schreibpfade): `save_schusszettel`, Extern-API `PATCH /extern/matches/{id}`, Spielplan erstellen/löschen, Startaufstellung, Vorteil, Mannschaftsänderungen (zuordnen, entfernen, Nachmeldung), Phasenwechsel. TTL als Sicherheitsnetz: 10 Minuten für laufende, 1 Stunde für abgeschlossene Veranstaltungen.
5. **Stampede-Risiko:** gering (2 Worker pro Stack). Ein einfacher Lock per `cache.add` für die Tabellenberechnung genügt bei Bedarf.
6. **Risiko veralteter Daten:** Zuschauer sollen Ergebnisse nach dem Speichern des Schusszettels sofort sehen. Mit Versionsschlüssel-Invalidierung ist das gegeben; eine reine TTL-Lösung würde bis zu 10 Minuten Verzögerung bedeuten und wird nicht empfohlen.
7. **Schulungsinstanz** (`docker-compose.training.yml`, ohne Redis): bleibt bei `LocMemCache`; der Cache-Code muss dort funktionieren (Alias fällt auf LocMem zurück), ein Redis ist dort nicht nötig.

**Erwartete Wirkung (Schätzung aus den Messwerten):** Eine gecachte öffentliche Antwort kostet nach P1 ca. 3 ms (Framework-Floor, siehe Ligen-Liste mit `CONN_MAX_AGE`) plus 0,3 ms Redis-Zugriff. Tabelle und Statistik wären damit etwa 20- bis 30-mal schneller; ein Ansturm auf die Tabelle am Wettkampftag belastet dann kaum noch die CPU.

## 6. Pagination-Empfehlungen

API-Form wie `GET /api/users/historie`: Query-Parameter `limit` (Default 50, max. 200) und `offset`, Antwort `{items, total}`. Weil das ein Bruch der bisherigen Antwortform (reines Array) ist, **nur mit neuer Route oder opt-in-Parameter** einführen (z. B. `GET /api/mitglieder?paginated=true` oder neuer Pfad), bis das Frontend umgestellt ist. Bestehende E2E- und Vitest-Tests, die das Array erwarten, bleiben so unverändert.

| Endpoint | Heute | Empfehlung | Begründung |
|---|---|---|---|
| `GET /api/mitglieder` | 656 KB bei 2 520 Mitgliedern (Admin) | **Pagination + Server-Suche** (`suche`, `verein_id`, `sort`) | Wächst linear mit Mitgliedern; `/verwaltung/mitglieder` lädt alles und filtert/sortiert im Browser (`DataTable`) → Umstellung auf serverseitiges Filtern nötig. Rollen-Scopes (Ligaleiter/Sportleiter) sind klein und kaum betroffen |
| `GET /api/nachrichten` | 136 KB bei 300 Nachrichten (Admin) | **Pagination** (neueste zuerst) | Posteingang wächst unbegrenzt; Ungelesen-Zähler ist separat (`/ungelesen-anzahl`) |
| `GET /api/wettkampftage` | 93 KB bei 250 Tagen | Filter `veranstaltung_id`/`sportjahr` zur Pflicht für große Rollen oder Pagination | Ohne Filter für Admin Gesamtbestand |
| `GET /api/mannschaften` | 168 KB bei 400 Mannschaften (Admin) | nach P2 Filter `sportjahr` serverseitig als Standard, optional Pagination | Frontend ruft meist mit `veranstaltung_id`/`verein_id`; der Gesamtaufruf ist der Ausnahmefall |
| `GET /api/vereine`, `/api/ligen`, `/api/veranstaltungen`, `/api/regionen` | 2–36 KB | **unpaginiert lassen** | klein und begrenzt (Dropdown-/Auswahlfunktion); P2 genügt |
| `GET /api/wettkampftage/{id}/spielplan` | 169 KB je Tag | unpaginiert lassen | 56 Matches sind fachlich eine Einheit; Größe stammt von eingebetteten Pfeilwerten (optional separates Laden, niedrige Priorität) |
| Öffentliche Listen (`/public/vereine`, `/public/ligen`, `/public/regionen`) | 3–14 KB | unpaginiert lassen | klein; später per Cache abfangen |

## 7. Vorschlag für Folge-Issues (werden nicht angelegt)

Reihenfolge nach Nutzen/Aufwand; Anlage erst nach Freigabe dieses Berichts (z. B. via `/feature`):

1. **Persistente DB-Verbindungen** (`CONN_MAX_AGE` + `CONN_HEALTH_CHECKS` per Env, Doku in `CLAUDE.md`/`docker-compose.yml`) – Aufwand S.
2. **N+1 in Admin-Listen beheben** (Vereine, Mannschaften, Veranstaltungen, Ligen, Wettkampftage-Zählung) inkl. `assertNumQueries`-Tests – Aufwand M.
3. **Tabellenverlauf effizienter berechnen** (inkrementell statt N-facher `_get_tabelle`) – Aufwand M; bestehende Scoring-Tests dürfen sich nicht ändern.
4. **Cache für öffentliche Berechnungen mit Redis-Alias und Versions-Invalidierung** (Compose: `maxmemory 96mb`, `volatile-lru`; Fallback LocMem im Schulungsbetrieb) – Aufwand L, Voraussetzung: Issue 1 und 2 sind umgesetzt und neu gemessen.
5. **Pagination + Server-Suche für Mitglieder und Nachrichten** (Backend + Frontend, opt-in-Route; E2E-Anpassungen erst nach Freigabe) – Aufwand M.
6. **Optional:** Wettkampftage-Liste/Spielplan-Payload verschlanken; Passen-Abfragen auf `match__wettkampftag__veranstaltung` umstellen – Aufwand S–M.

Nach jedem Issue die Messungen mit `tools/perf` wiederholen und die Werte in diesem Bericht fortschreiben.

## 8. Gefundene Auffälligkeiten ohne Handlungsbedarf in diesem Issue
- Keine Bugs gefunden, die sich ohne Verhaltensänderung beheben ließen. `GET /api/public/ligen/{id}/bracket` antwortet für Satzsystem-Ligen mit 409 (gewollt); der Admin-Endpoint für Einsatzübersicht liefert für fremde Ligaleiter 403 (gewollt).
- Die Test-JWT-Warnung („HMAC key too short") betrifft nur die Wegwerf-Schlüssel der Messumgebung, nicht Prod.
