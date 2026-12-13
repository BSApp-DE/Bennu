# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Hosting & Tickets (seit 2026-12-12: GitHub)

Repo: `github.com/BSApp-DE/bennu` (CI: `.github/workflows/ci.yml`, Image: `ghcr.io/bsapp-de/bennu`). Tickets laufen über GitHub-Issues, Zugriff per `gh`-CLI (kein MCP). **Issue-Nummern `#N` in älteren Commits, Changelog und Doku sind GitLab-Nummern** (Altsystem `gitlab`-Remote); die offenen GitLab-Issues wurden mit neuen Nummern übernommen (Hinweis „Migriert von GitLab #N“ im Issue-Text).

## Feature-Workflow

**Ablauf pro Feature:**
1. **Fachliche Analyse:** Kläre die Geschäftsregeln, Berechnungen oder Validierungen anhand von `FACHLICHKEIT.md` und der Anwenderdokumentation (siehe unten). Sollte etwas unklar sein, frage nach.
2. **Frontend First (SvelteKit):** Implementiere das Feature im SvelteKit-Frontend. Definiere die TS-Interfaces so, wie das Frontend sie idealerweise verarbeiten kann.
3. **Backend Contract (Pydantic):** Erstelle in Django die Pydantic-Schemas (`schemas.py`), die exakt auf die TS-Interfaces des Frontends mappen.
4. **Backend Implementation (Django-Ninja):** Implementiere den API-Endpunkt (`api.py`) inkl. Business-Logik in modernes Python/Django.
5. **Doku aktualisieren:** Ändert das Feature für App-Nutzer sichtbares Verhalten (neue Seite, geänderter Workflow, neue Rolle/Berechtigung), gehört das Anlegen oder Aktualisieren des passenden `frontend/content/bereiche/*.md`-Artikels (siehe unten) zum Abschluss der Umsetzung dazu — nicht als separates Folge-Ticket nachschieben.
6. **Changelog pflegen:** Ändert das Feature für App-Nutzer sichtbares Verhalten, gehört ein kuratierter Eintrag in `frontend/content/changelog/changelog.md` (siehe `/hilfe/changelog`, Issue #54) zum Abschluss der Umsetzung dazu — nicht als separates Folge-Ticket nachschieben. Übernimmt der Skill **`/changelog <kurzbeschreibung>`** (Claude Code: `.claude/commands/changelog.md`, OpenCode: `.opencode/commands/changelog.md`, Issue #55): ergänzt einen fachlichen Bullet unter `## Unreleased` und stampt die Sektion zu einer Versions-Nummer (`## v<IID> - <Datum>`, Werte aus `/api/version`, Issue #53), sobald zwischenzeitlich main gebaut wurde (geprüft wird, ob der letzte Commit, der `changelog.md` selbst geändert hat, per `git merge-base --is-ancestor` Vorfahr von `origin/main` ist — **nicht** der aktuelle `DEV`-Tip, der zwischen zwei `/changelog`-Aufrufen für gewöhnlich mit changelog-fremden Commits weiterläuft, siehe Issue #57 Folgefix; reiner Hash-Vergleich der Branch-HEADs funktioniert ebenfalls nicht, da ein GitHub-Merge immer einen neuen Merge-Commit-Hash erzeugt, Issue #53 Folgefix). Kein Freigabe-Gate — mechanischer Abschluss-Schritt für bereits freigegebene Arbeit, analog `/dokumentation`.

## Doku-Meldungen (Label `DOKU`)

Nicht-Entwickler (interne, vertrauenswürdige Verbandsmitarbeiter ohne Git-Kenntnisse) melden fehlende oder veraltete Anwenderdoku als GitHub-Issue mit dem Label `DOKU` (Farbe `#c39953`). Dafür gibt es den eigenen Skill **`/dokumentation <issue-nummer>`** (Claude Code: `.claude/commands/dokumentation.md`, OpenCode: `.opencode/commands/dokumentation.md`) — er liest Issue + App-Code + `FACHLICHKEIT.md`, pflegt ausschließlich `frontend/content/bereiche/*.md`, committet direkt auf `DEV` und schließt das Issue. Anders als `/feature`/`/work-on` **kein Freigabe-Gate** vor dem Commit, da die Ersteller vertrauenswürdig sind.

**Abgrenzung:** `DOKU`-Issues sind kein Feature-/Bug-Umfang — `/triage-and-fix` behandelt sie nicht (bricht mit Verweis auf `/dokumentation` ab, statt sie fälschlich als Code-Ticket abzuarbeiten).

## Git-Workflow (Branch-Schutz)

**Der `main`-Branch ist geschützt.** Direkte Commits oder Pushes auf `main` sind verboten — alle Änderungen laufen ausschließlich über Pull Requests.

**`DEV` ist der Zwischen-Branch.** Er liegt zwischen Feature-Arbeit und `main` und dient als Sammel-/Integrationsbranch, bevor eine produktive Version in `main` gemerged wird. Direkte Commits auf `DEV` sind erlaubt — kein PR-Zwang wie bei `main`.

**Vor jeder Arbeit prüfen:**
1. `git branch --show-current` ausführen — bin ich auf `main`?
2. Falls ja: **sofort stoppen** und auf `DEV` wechseln (`git checkout DEV`).
3. Niemals `git push origin main` oder `git commit` auf `main` ausführen.

**Ablauf:**
- **Standardfall — auf `DEV`:** direkt weiterarbeiten, committen, pushen. Kein eigener Feature-Branch nötig, keine Rückfrage erforderlich.
- **Einen neuen Feature-Branch nur nach expliziter Rückfrage beim User anlegen** — nicht eigenständig entscheiden, auch nicht bei größeren oder riskanteren Änderungen. Erst nach Zustimmung `git checkout -b feature/<beschreibung>` von `DEV` abspalten.
- Läuft die Arbeit auf einem Feature-Branch: dort committen → PR gegen `DEV` erstellen → Review → Merge nach `DEV`.
- `DEV` sammelt Änderungen, bis eine produktive Version fertig ist → dann PR von `DEV` nach `main` → Review → Merge (hier zwingend PR, kein direkter Merge).
- Nach jedem Feature-Branch-Merge: lokalen Feature-Branch aufräumen, betroffenen Branch (`DEV` bzw. `main`) pullen.

### Release-Freeze & Hotfixes (Stand 2026-11-10: Saison läuft, `main` = Produktion)

Solange die Saison läuft, ist `main` **eingefroren**: Dort landen ausschließlich Bugfixes für Produktion, **niemals ein `DEV`-Merge** (der würde unfertige Features und deren Migrationen mitziehen). `DEV` arbeitet normal an Features weiter. Der Freeze endet nur auf ausdrückliche Anweisung des Users (z. B. in der Pause nach der Saison → dann PR `DEV` → `main`).

**Vor jedem Bugfix klären — ist der Fehler in Produktion?**
- `git fetch origin` und prüfen, ob der betroffene Code in `origin/main` existiert bzw. der Fehler dort reproduzierbar ist (z. B. `git log origin/main -- <datei>`, `git show origin/main:<datei>`).
- **Ja (Bug in Prod)** → **Hotfix-Flow**, nicht auf `DEV` fixen.
- **Nein (Fehler nur in unveröffentlichtem `DEV`-Code)** → normal auf `DEV` fixen.
- Unsicher → beim User nachfragen, nicht raten.

**Hotfix-Flow:**
1. `git fetch origin && git checkout -b hotfix/<beschreibung> origin/main` (nie direkt auf `main` committen).
2. Minimal fixen: nur der Bugfix, **keine Refactorings, keine Features, möglichst keine Migration** (siehe Migrations-Regeln). Test für den Fehler ergänzen.
3. Committen, pushen, **PR gegen `main`** erstellen (Review durch den User). Nach dem Merge baut die Pipeline den Prod-Container; der User setzt anschließend das Tag `prod-<JJJJ-MM-TT>`.
4. **Rück-Merge nach `DEV`** (zwingender Abschluss, sonst driftet `DEV` ab): `git checkout DEV && git merge origin/main`. Danach die Migrations-Prüfung (unten) und `changelog.md`-Konflikte lösen (Hotfix-Eintrag aus `main` und `## Unreleased` von `DEV` beide behalten).
5. Ticket-Label `IN REVIEW` wie gewohnt; im Abschluss-Kommentar den Hotfix-Branch/PR nennen.

Gilt für `/triage-and-fix`, `/work-on` und jede andere Bug-Behandlung. Features (`FEATURE`, `/feature`, `/work-on` zu Feature-Issues) gehen weiterhin ausschließlich nach `DEV`.

### Migrations-Regeln (Prod-DB vs. `DEV`)

Die Prod-Datenbank kennt nur die Migrationen aus `main`. `DEV` enthält zusätzlich unveröffentlichte Migrationen. Daraus folgen **zwingende** Regeln (jeder Verstoß ist ein Produktionsrisiko):

- **Migrationen, die in `origin/main` existieren, sind unantastbar:** nie ändern, löschen, umbenennen, umnummerieren oder squashen — sie sind in Prod bereits angewendet.
- **Vor jedem `makemigrations`:** `git fetch origin` und prüfen, welche Migrationen `origin/main` hat und welche `DEV` bereits eigene unveröffentlichte (`git diff --stat origin/main -- '*/migrations/'`). Nie blind die nächste Nummer vergeben, ohne die neueste Migration beider Branches zu kennen.
- **Hotfix-Migration vermeiden.** Lässt sich ein Bug nur mit Schemaänderung beheben, vorher beim User nachfragen. Ist sie unumgänglich: auf dem Hotfix-Branch mit der nächsten Nummer nach dem Stand von `origin/main` anlegen, abwärtskompatibel (nullable/Default, kein Drop/Rename), idempotent.
- **Nach dem Rück-Merge `main` → `DEV` (und nach jedem Merge von `main`) immer prüfen:**
  1. `python manage.py makemigrations --check --dry-run` — meldet „Conflicting migrations“ oder neue Änderungen → beheben.
  2. Zwei Leaf-Nodes in einer App (eine aus `main`, eine aus `DEV`): die **unveröffentlichte `DEV`-Migration** umnummerieren und ihre `dependencies` auf die neue `main`-Migration umstellen (bevorzugt, da noch nirgends produktiv angewendet). Nur wenn die `DEV`-Migration bereits in einer gemeinsam genutzten Test-/Staging-DB lief: stattdessen `makemigrations --merge`.
  3. Frische SQLite-DB: `python manage.py migrate` komplett durchlaufen lassen; zusätzlich `python manage.py test` für die betroffenen Apps.
- **Datenmigrationen** (z. B. Backfill für neue Modelle) müssen idempotent sein, vom Schema-Stand der `main`-Migrationen ausgehen, mit `RunPython(..., reverse_code=noop)` und gegen **eine Kopie echter Prod-Daten** probiert werden, bevor sie in `main` gehen (Laufzeit, Constraints, `PROTECT`-Referenzen).
- **Vor dem Release `DEV` → `main`:** Reihenfolge der Migrationen auf Linearität prüfen (`makemigrations --check`), Backup der Prod-DB einplanen, Migrationen gegen Prod-Daten-Kopie testen, Rückweg (Restore) klären. Der Release-PR benennt alle enthaltenen Migrationen ausdrücklich.
- **Container:** `entrypoint.sh` führt `migrate` automatisch beim Start aus — ein fehlerhaftes Migrationsset in `main` migriert also sofort die Prod-DB. Deshalb darf nichts nach `main`, was nicht gegen eine Prod-Kopie getestet ist.

## Schema-Feldnamen Englisch (harte Regel, Issue #202)

**Feldnamen in Pydantic-Schemas (Backend) und TypeScript-API-Interfaces (Frontend) sind ausschließlich Englisch** — kein Deutsch, keine andere Sprache. Die Regel gilt für **jede künftige Implementierung, egal was im Ticket steht** (nennt ein Ticket deutsche Feldnamen, wird beim Umsetzen übersetzt).

- **Gilt für:** JSON-Keys der Schemas (Request und Response), TS-Interfaces, **Query-Parameter** (seit 2026-11-19) und Multipart-Feldnamen (`photo` statt `foto`); Request/Response einer Ressource nutzen identische Namen.
- **Gilt nicht für:** Datenwerte (Rollen-Keys `SPORTLEITER`, Phasen `GEPLANT`, …), DB-Modellfelder, Fehlermeldungen, UI-Texte/i18n, URL-Pfade (inkl. Pfadparameter-Namen) und die **Externe API** (`/api/extern/*`, wird gesondert betrachtet).
- **Übersetzung:** immer gemäß [`docs/schema-glossar.md`](./docs/schema-glossar.md). Fehlt ein Begriff, dort in derselben Änderung ergänzen (und in `GERMAN_TOKENS` des Guard-Tests).
- **Mapping:** ORM-Modellfelder bleiben unverändert; Response über Pydantic-Resolver (`resolve_<feld>`) bzw. `Field(validation_alias=...)`, Request-Felder explizit in `api.py` auf das Modell abbilden.
- **Guard-Test:** `accounts/tests/test_schema_english.py` prüft alle Pydantic-Modelle und alle Query-Parameter der Projekt-Apps auf deutsche Namen (Extern-API ausgenommen). `PENDING_CLASSES` und `PENDING_QUERY_PARAMS` enthalten, was noch umgestellt werden muss (Issues #203–#208); jede Umstellung entfernt ihre Einträge daraus, nach #208 müssen beide Listen leer sein. Neue Schemas dürfen **nie** in die Liste aufgenommen werden.

## Fachliche Domänenlogik

→ **Siehe [`FACHLICHKEIT.md`](./FACHLICHKEIT.md)** für Rollen, Geschäftsregeln, Schlüsselentitäten und offene Features.
Diese Trennung hält CLAUDE.md schlank. Bei fachlichen Fragen immer zuerst dort nachschlagen.

## Fachliche Dokumentation & Vorgehen bei Unklarheiten

- **Fachliche Dokumentation:** Die offizielle Anwenderdokumentation liegt als Docs-as-Code unter `frontend/content/bereiche/*.md`, ausgeliefert über die `/hilfe`-Route der App. Seit Abschluss der Content-Migration (Issue #46) ist BookStack (`docs.bsapp.de`) abgelöst.
- **Anweisung:** Wenn ich dir ein Feature nenne, greife auf die passenden Artikel unter `frontend/content/bereiche/` zu, um die fachliche Logik und die Erwartungshaltung des Nutzers zu verstehen.
- **Docs-as-Code (`frontend/content/bereiche/`):** Seit Issue #42 wird die Anwenderdokumentation als Markdown im Frontend-Repo gepflegt (`frontend/content/bereiche/*.md`, ausgeliefert über `/hilfe`) — damit laufen Doku und Code nie auseinander. Jedes Feature, das für App-Nutzer sichtbares Verhalten ändert, pflegt den passenden Artikel mit (siehe Feature-Workflow oben).

### `content/bereiche/*.md`-Konventionen (Issue #42/#43/#46)

- **Pro Route ein eigener Artikel — nie mehrere Routen in einem Artikel bündeln.** Auch wenn Seiten fachlich eng zusammengehören (Vereinsübersicht → Vereinsdetails → Mannschaft → Schütze sind vier Routen → vier Artikel), bekommt jede SvelteKit-Route ihre eigene `.md`-Datei. Artikel verlinken sich stattdessen gegenseitig (`[Text](/hilfe/slug)`). Die Route→Slug-Zuordnung fürs kontextsensitive Hilfe-Icon (#43) liegt in `frontend/src/lib/help/routeHelp.ts` — ein Eintrag pro dokumentierter Route. **Dokumentierte Ausnahme:** `/login`, `/register`, `/passwort-vergessen`, `/zugang-anfragen` teilen sich bewusst einen Artikel (`anmeldung.md`) — trivialer, einzusammenhängender Auth-Flow, alle Routen zeigen in `routeHelp.ts` auf denselben Slug. Details siehe `FACHLICHKEIT.md` („Hilfe-Abdeckung: bewusste Ausnahmen").
- **Illustrationen: echte Komponenten statt Screenshots, wo sinnvoll.** Kleine, präsentationelle UI-Elemente (Icons, Buttons, Badges, Alerts) werden per mdsvex direkt im Markdown als echte Sveltestrap-Komponente eingebettet (`<script>import { Icon } from '@sveltestrap/sveltestrap';</script>`, dann `<Icon name="..." />` im Fließtext) — nie stale, da identischer Code wie im echten UI. Ganze datengetriebene Seiten/Routen **nicht** live einbetten (echte Backend-Calls, Auth-Kopplung, Datenschutz-Risiko bei echten Nutzerdaten) — dafür bleibt eine textliche Beschreibung.
  - **mdsvex-Falle:** Beginnt ein Markdown-Listenpunkt (`- ...`) direkt mit einer Komponente, parst mdsvex den Rest der Zeile nicht mehr als Markdown — `**fett**`/`[Link](...)` bleibt als roher Text stehen. Label-Text muss im Listenpunkt zuerst kommen, die Komponente danach (`- **Label** <Icon .../> — Beschreibung`, nicht `- <Icon .../> **Label** — Beschreibung`).
- **Workflow-übergreifende Doku (`frontend/content/workflows/`, Issue #47):** Artikel, die mehrere Seiten/Rollen übergreifen (z.B. „Wettkampftag durchführen"). Gleiche Frontmatter-Konvention wie `bereiche/` (`title`, `rollen`; optional `teaser` für die Kachel auf `/hilfe`), aber flach gelistet (keine Rollen-Gruppierung wie bei `bereiche/`). Eigene Route `frontend/src/routes/hilfe/arbeitsablaeufe/[slug]` (mirrort `hilfe/[slug]`, gleiches 404-Handling). `/hilfe` ist ein Doku-Hub: `frontend/src/routes/hilfe/+layout.svelte` bindet eine persistente `HilfeSidebar.svelte` ein (Arbeitsabläufe flach oben, Bereiche darunter nach Rolle in `<details>`-Gruppen, aktiver Artikel hervorgehoben), sichtbar auf `/hilfe`, `/hilfe/[slug]` und `/hilfe/arbeitsablaeufe/[slug]`. Gemeinsame Metadaten-Aufbereitung (Glob + Rollen-Gruppierung) liegt in `frontend/src/lib/help/content.ts`, von Sidebar und `/hilfe`-Übersicht genutzt. `DocArticle.svelte` bekommt dafür ein optionales Prop `dir: 'bereiche' | 'workflows' = 'bereiche'` (zwei statische `import.meta.glob`-Aufrufe dahinter, da der Glob-Pfad keine Variable erlaubt) — bestehender `slug`-only Aufruf bleibt unverändert kompatibel. Menüpunkt „Hilfe" im Benutzerdropdown (zwischen „Durchführung" und Trenner) verlinkt auf `/hilfe`.
- **Unklarheit und Menüführung:** solltest du eine Fachlichkeit nicht verstehen, frage nach. Auch wenn du nicht genau weißt unter welchen Menüpunkt du die Implementierung im Frontend positionieren sollst, frage nach.
- **BUSINESS Logik:** Business Logik gehört in das Backend. Wenn du die Logik nicht verstehst, frage nach, rate nicht.

## Stack

- **Backend:** Django 6 + Django Ninja (REST/OpenAPI) + django-ninja-jwt
- **Frontend:** SvelteKit 2 + Svelte 5 (runes mode) + TypeScript + Bootstrap 5 / Sveltestrap
- **Database:** SQLite (dev); swap to PostgreSQL/MySQL for production
- **Auth:** JWT access tokens (15 min) + refresh tokens (7 days, rotating)

## Commands

### Backend
```bash
cd backend
source .venv/bin/activate
python manage.py migrate
python manage.py runserver          # http://localhost:8000
python manage.py check              # Django system checks
python manage.py test accounts wettkampf vereinsverwaltung user_management  # Alle Tests
python manage.py test accounts      # Nur accounts-Tests
python manage.py test accounts.tests.test_auth.LoginTests  # Einzelne Test-Klasse
SECRET_KEY=... python -m coverage run --source=. --omit="*/migrations/*,*/tests/*,manage.py,*/management/commands/seed_*.py" manage.py test accounts wettkampf vereinsverwaltung user_management einstellungen homepage && python -m coverage report --fail-under=70
```

### Frontend
```bash
cd frontend
npm run dev        # http://localhost:5173
npm run build
npm run check      # TypeScript + Svelte type checking
npm run lint       # Prettier + ESLint (check only)
npm run format     # Auto-format
npm test                 # Alle Tests einmalig (CI/CD)
npm run test:watch       # Tests im Watch-Mode
npm run test:coverage    # Tests mit Coverage-Report
npm run test:e2e         # Playwright E2E-Tests (Dev-Server muss laufen)
npm run test:e2e:ui      # Playwright UI-Runner
```

API docs (Swagger UI): `http://localhost:8000/api/docs`

## Frontend Testing

**Stack:** Vitest + @testing-library/svelte (v5, Svelte 5-kompatibel) + happy-dom

**Konfiguration:** `frontend/vitest.config.ts` (separate von `vite.config.ts`, da `sveltekit()` SSR-kompiliert — Tests brauchen `svelte()` direkt mit `resolve.conditions: ['browser']`)

**Struktur:**
```
frontend/src/tests/
  setup.ts                    ← jest-dom Matchers + i18n-Init
  mocks/                      ← Statische Mocks für $app/navigation, $app/environment, $app/stores
  components/                 ← Tests für Breadcrumb, AuthCard, FormField, PermGuard, DataTable, ConfirmModal, ToastContainer
  routes/                     ← Tests für alle Seiten (home, login, register, profile, ligen, vereine, ...)
  stores/                     ← Tests für auth, toast
  api/                        ← Tests für client (APIError, HTTP-Methoden)
```

**Konventionen:**
- `vi.hoisted()` für Mock-Objekte in `vi.mock()`-Factories (wegen Hoisting)
- Wrapper-`.svelte`-Dateien für Snippet-basierte Komponenten (AuthCard, PermGuard)
- Tests prüfen echte DE i18n-Strings (kein Key-Matching)
- `waitFor()` für asynchrone Lade-States (Spinner verschwindet)
- Jede neue Seite/Komponente bekommt Tests: Happy-Path + wichtige Edge-Cases

## E2E Testing (Playwright)

**Stack:** Playwright, Config `frontend/playwright.config.ts` — läuft gegen echten Dev-Server (`baseURL`, Default `http://localhost:5173`), kein Mocking wie bei Vitest.

**Struktur:**
```
frontend/tests/e2e/
  auth.spec.ts
  kernprozess.spec.ts           ← Kern-Workflow durch mehrere Seiten/Rollen hinweg
  nachrichten.spec.ts
  navigation.spec.ts
  public-read-path.spec.ts
  veranstaltung-crud.spec.ts
  fixtures/                     ← Test-Setup/Helper (z.B. Login, Seed-Daten)
  pages/                        ← Page-Object-Helper
```

**Konventionen:**
- Locale fix auf `de-DE` (App-Default ist EN, alle Selektoren nutzen aber deutsche i18n-Strings — siehe Kommentar in `playwright.config.ts`)
- `npm run test:e2e` (headless) / `npm run test:e2e:ui` (Playwright UI-Runner) — Dev-Server muss vorher laufen (`npm run dev`, Backend `python manage.py runserver`)
- **Ein Feature, das einen bestehenden User-Flow ändert (neue Pflichtfelder, geänderte Navigation, neue/entfernte Buttons in einem abgedeckten Flow), muss den betroffenen E2E-Test mitziehen** — nicht nur Unit-/API-Tests. Gleiche Read-Only-Regel wie unten in „Teststrategie" beschrieben: bestehende Specs nur nach Rückfrage anfassen, neue Specs/Schritte für neue Features frei ergänzen.
- **`getByRole('button', {name, exact: true})` — Vorsicht bei Icon+Text auf getrennten Template-Zeilen:** Steht `<Icon .../>` und der i18n-Text im Svelte-Template auf zwei Zeilen (statt `<Icon .../>{label}` auf einer Zeile), kompiliert Svelte den Zeilenumbruch dazwischen zu einem echten führenden Leerzeichen-Textknoten (`<button> Text</button>`, nicht `<button>Text</button>`). `exact: true` vergleicht das wörtlich und matcht dann **nie** — Playwright wartet dann bis zum Timeout ohne Fehlermeldung, sieht wie ein Hänger/Performance-Problem aus, ist aber ein reiner Matching-Fehler. Erkennbar über `locator.ariaSnapshot()` (zeigt den führenden Space) oder einfach `exact: true` weglassen (Substring-Match reicht i.d.R., da Labels page-weit eindeutig sind).

## Backend Testing

**Ziel:** ≥ 70% Gesamt-Abdeckung (CI-Schwelle `--fail-under=70`, Stand 2026-06-08; war zwischenzeitlich auf 85% bei strengerer Schwelle 80%, aber neue Module wie `einstellungen`/`homepage`/`print_views`/`public_api`/`extern_api` wuchsen schneller als die Testsuite — Schwelle wurde abgesenkt, um die Pipeline grün zu halten, statt Tests künstlich zu erzwingen). Seed-/Dev-Tool-Management-Commands (`*/management/commands/seed_*.py`) werden per `--omit` aus der Coverage-Messung ausgeschlossen, da sie reine Einmal-Skripte ohne Fachlogik sind.

**Bekannte Coverage-Lücken** (Kandidaten für künftige Test-Ergänzungen): `wettkampf/public_api.py` (~26-50%), `wettkampf/extern_api.py` (~36-56%).

### Struktur

Jede Django-App hat ein `tests/`-Verzeichnis:
```
backend/
  accounts/tests/test_auth.py
  user_management/tests/test_api.py
  vereinsverwaltung/tests/test_api.py, test_edge_cases.py, test_logo_and_ligaleiter.py
  wettkampf/tests/test_api.py, test_scoring.py, test_schusszettel.py, test_edge_cases.py
  tests_base.py          ← gemeinsame BaseAPITestCase + Fixture-Helpers
```

### BaseAPITestCase (`backend/tests_base.py`)

Basis für alle Tests. Stellt bereit:
- `self.make_user(username, password, **kwargs)` — normaler User
- `self.make_staff(username='staff')` — Staff-User
- `self.auth(user)` → `{'HTTP_AUTHORIZATION': 'Bearer <token>'}` — JWT-Auth-Header für `self.client.*`-Aufrufe
- `self.grant(user, 'codename', ...)` — Permissions vergeben + Cache leeren
- `self.post_json(url, data, user=None)`, `self.patch_json(...)`, `self.get(...)`, `self.delete(...)` — HTTP-Shortcuts
- Fixture-Helpers: `make_region`, `make_verein`, `make_mitglied`, `make_disziplin`, `make_liga`, `make_veranstaltung`, `make_wettkampftag`, `make_mannschaft`

### Konventionen

- **`make_veranstaltung(ligaleiter=...)` ist ein No-Op:** Seit Issue #8 existiert `Veranstaltung.ligaleiter` nicht mehr — Zuständigkeit läuft ausschließlich über `Liga.verantwortlicher`/`Liga.co_verantwortliche`. Der `ligaleiter`-Parameter bleibt aus Abwärtskompatibilität in der Signatur, wird aber ignoriert. Für Scoping-Tests stattdessen `liga.verantwortlicher = user; liga.save()` bzw. `liga.co_verantwortliche.add(user)` verwenden.
- **Jeder neue Controller braucht Tests** für: Happy-Path (200/204), Forbidden (403), Not Found (404), Duplikat-Validierungen (409/400), Unauthenticated (401).
- **Scoring-Logik** direkt über `_calc_und_speichere_punkte`, `_get_tabelle`, `_validate_spielplan_template` testen (Unit-Tests ohne HTTP).
- **File-Uploads** via `encode_multipart(BOUNDARY, {'logo': SimpleUploadedFile(...)})` + `content_type=MULTIPART_CONTENT` (Django Test-Client PATCH/POST).
- **RBAC testen:** Immer Forbidden-Fall für nicht-berechtigte User und Staff-Fall prüfen.
- **Phase-Abhängigkeiten:** Veranstaltungs-Phase (`GEPLANT`/`LAUFEND`/`ABGESCHLOSSEN`) bestimmt, welche Operationen erlaubt sind — alle Phase-Übergänge testen.
- **`seed_roles` läuft nicht in Tests:** Django Groups (Sportleiter, Ligaleiter, Ausrichter, Admin) existieren nicht automatisch in der Test-DB. Wenn Code `Group.objects.get(name='Sportleiter')` aufruft, muss die Gruppe in `setUp()` angelegt werden: `Group.objects.get_or_create(name='Sportleiter')`.
- **E-Mail-Tests:** `@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')` auf die Testklasse setzen. Gesendete Mails landen in `django.core.mail.outbox` (Liste, wird vor jedem Test automatisch geleert).

## Architecture

### Backend layout
- `backend/backend/` — project config: `settings.py`, `urls.py` (routes `/api/` and `/django-admin/`). Django Admin ist unter `http://localhost:8000/django-admin/` erreichbar (Trailing Slash zwingend, sonst greift der SPA-Catch-All).
- `backend/api.py` — central `NinjaExtraAPI` instance; registers JWT controller and all app controllers here
- `backend/accounts/` — auth module: `api.py` (AuthController with `/auth/register`, `/auth/me`, `/auth/profile`, `/auth/change-password`), `schemas.py` (Pydantic: RegisterSchema, UserSchema)
- `backend/user_management/` — user/group management: `api.py` (UserController at `/users`, GroupController at `/groups`), `schemas.py`

**New Django app convention:** When adding a new top-level `/api/` resource, create a new Django app (`__init__.py`, `schemas.py`, `api.py`), register its controller in `backend/api.py`. `apps.py` is optional — only needed for signals or custom `ready()` hooks.

**Django ORM — Kind-Datensätze ersetzen:** Wenn ein Endpoint "alle Kind-Objekte eines Elternobjekts neu setzen" implementiert (z.B. alle Passen eines Matches), immer `filter(...).delete()` + `create()` verwenden — **niemals `update_or_create()`**. `update_or_create` löscht keine alten Einträge und akkumuliert veraltete Datensätze.

**Django ORM — Constraints bei Regeländerungen:** Wenn eine Eindeutigkeitsregel auf Applikationsebene entfernt wird (z.B. `if ... exists(): raise HttpError(409)`), immer auch `class Meta: constraints` im betroffenen Model prüfen. DB-Level-`UniqueConstraint` separat entfernen + `makemigrations` + `migrate` — sonst `IntegrityError` trotz entferntem App-Check.

**Django Admin vs. Frontend:** Django Admin (`/admin/`) ist nur für reine Admin-Stammdaten gedacht, die ausschließlich von der Rolle „Admin" gepflegt werden und kein eigenes Frontend brauchen (z. B. `Region`). Alle anderen Modelle — also alles was normale Benutzer, Vereinsverantwortliche oder andere Rollen verwalten — müssen vollständig über das SvelteKit-Frontend verwaltbar sein. Kein „ich mach das schnell im Admin" als Ersatz für fehlendes Frontend.

### Frontend layout
- `src/lib/api/client.ts` — low-level `HTTPClient`; throws `APIError` on non-2xx; setzt `credentials: 'include'` global (für HttpOnly-Cookie)
- `src/lib/api/auth.ts` — typed wrappers: `login`, `cookieRefresh`, `cookieLogout`, `me`, `register`
- `src/lib/api/public.ts` — public API wrappers (no auth token); all types for public-facing data
- `src/lib/stores/auth.svelte.ts` — `AuthStore` (Svelte 5 runes); Access-Token nur im Memory (`$state`), kein `localStorage`; `init()` holt Token immer via Cookie-Refresh
- `src/lib/config.ts` — reads `PUBLIC_API_URL` and `PUBLIC_ALLOW_REGISTRATION` from env
- `src/routes/` — file-based routing; `+layout.svelte` initializes auth state and renders navbar

### Auth flow (MFA)
Login jetzt zweistufig:
1. `POST /auth/login` → Bei User mit aktivem TOTP: `{mfa_required:true, mfa_token, method:'totp'}`. Bei User mit E-Mail: `{mfa_required:true, mfa_token, method:'mail'}` (Mail-OTP automatisch gesendet). Bei User ohne beides: direkter Cookie-Login wie bisher.
2. `POST /auth/mfa/verify` → Code prüfen → Access-Token + Refresh-Cookie.

**MFA-Cache:** OTP-Tokens liegen im Django-Cache. Mit mehreren Gunicorn-Workern **muss** ein shared Cache verwendet werden (DB-Cache, Redis o.ä.) — `LocMemCache` ist worker-lokal, Token-Lookup schlägt dann fehl.
- In `docker-compose.yml`: `CACHE_BACKEND=django.core.cache.backends.db.DatabaseCache`
- `entrypoint.sh` führt `python manage.py createcachetable` aus

**Django-Admin MFA:** `accounts.middleware.AdminMFAMiddleware` greift nach dem Django-Admin-Login, prüft `session['admin_mfa_verified']`. MFA-View unter `/django-admin/mfa-verify/`.

**Externe API** (`POST /api/extern/auth`): Code→Bearer-Token-Tausch, kein Benutzername/Passwort → **kein MFA**.

TOTP: Standard RFC 6238, 6-stellig, via `pyotp`. Setup/Confirm/Delete unter `/api/auth/mfa/totp/...`.
Admin kann TOTP eines Users zurücksetzen: `DELETE /api/users/{id}/totp` (Staff-only).

**SvelteKit — `goto()` innerhalb derselben Route:** Wenn `goto()` nur einen URL-Parameter wechselt (z.B. `[match_id]`), wird die Komponente **nicht** neu gemountet — `onMount` läuft nicht, alle `$state`-Variablen behalten ihre Werte. Daher muss `loadData()` am Anfang **alle** relevanten State-Variablen explizit zurücksetzen (phase, selections, vals, etc.) bevor die neuen Daten geladen werden.

## Docker

The app runs as a single container: Django serves both the REST API and the SvelteKit SPA.

```bash
docker build -t webapp .
docker run -p 8000:8000 \
  -e SECRET_KEY=changeme \
  -e ALLOWED_HOSTS=localhost \
  -e ALLOW_REGISTRATION=False \
  webapp

# Or with docker-compose:
docker compose up --build
```

**Build flow:** Node (stage 1) builds the SvelteKit static files → Python image (stage 2) runs Django. The frontend `build/` directory is copied to `/app/frontend_build/` and served by whitenoise from the root URL. Django's catch-all view (`urls.py`) serves `index.html` for SPA routes. Django admin static files are served at `/static/` (collected on startup).

**Gunicorn-Timeout (`entrypoint.sh`):** `--timeout 30` (Default). Die früher CPU-bound WeasyPrint-PDF-Generierung (Schusszettel mit 20+ Begegnungen konnte >30s dauern) wurde per Epic #70 auf PDFme umgestellt — PDF-Rendering läuft jetzt im Browser, das Backend liefert nur noch leichtgewichtige Merge-Daten (`wettkampf/print_views.py`). Der hochgesetzte Timeout war dafür da und ist damit hinfällig; der lange DB-Restore-Lauf (`backup_manager`) läuft ohnehin asynchron im Huey-`worker`-Service, nicht im Gunicorn-Request-Zyklus.

**`ALLOW_REGISTRATION`** (default `False`) is read by Django at runtime and exposed via `GET /api/config` so the frontend can show/hide the Register link without a rebuild.

## Environment

Copy `.env.example` to `.env` in the repo root. Key variables:
- `SECRET_KEY` — Django secret key (**Pflicht** — fehlt er, startet Django nicht)
- `DEBUG` — `True` in dev, `False` in prod (Default: `False`)
- `ALLOW_REGISTRATION` — set to `False` to disable public sign-up
- `CORS_ALLOWED_ORIGINS` — add frontend origin in production
- `CACHE_BACKEND` / `CACHE_LOCATION` — optional; Default: `LocMemCache`. In Prod mit mehreren Gunicorn-Workern Redis/Memcached empfohlen (Rate-Limiter zählt sonst pro Prozess)
- `PUBLIC_RATE_LIMIT` / `PUBLIC_RATE_LIMIT_WINDOW_SECONDS` / `PUBLIC_RATE_LIMIT_WHITELIST` — optional (Issue #122); Rate-Limit für `/api/public/*` je Client-IP über `backend.request_utils.PublicRateLimitMiddleware`. Default 600 Anfragen/60 s, `0` = aus; Whitelist = kommagetrennte IPs/CIDRs zentraler Anwendungen (z.B. Scoring-App) ohne Limit. Antwort bei Überschreitung: 429 + `Retry-After`
- `DB_CONN_MAX_AGE` — optional, nur mit `DB_ENGINE` (PostgreSQL); Sekunden, Default `60` (Issue #101). Persistente DB-Verbindungen statt einer neuen Verbindung pro Request (spart ca. 9-10 ms CPU je Request, siehe `docs/performance-analyse.md`); `0` stellt das alte Verhalten wieder her. `CONN_HEALTH_CHECKS` ist dort fest aktiv. Die SQLite-Konfiguration (Dev/Tests) bleibt unverändert.

In Docker the frontend API URL is hardcoded to `/api` (same origin); the Vite dev server proxies `/api` → `http://localhost:8000` locally so no env var is needed in dev either.

**Vite dev proxy** (`frontend/vite.config.ts`): Proxies both `/api` and `/media` to `http://localhost:8000`. The `/media` proxy is essential for uploaded logo images (Django `MEDIA_URL=/media/`) to load in development.

## RBAC / Berechtigungen

Django's eingebautes Groups-&-Permissions-System wird genutzt. Gruppen und Rechte werden über `/api/auth/me` ans Frontend geliefert.

### Rollen-Seeding
- Standard-Rollen werden per `python manage.py seed_roles` angelegt (idempotent, läuft im Docker-Entrypoint automatisch).
- Rollendefinition: `backend/accounts/management/commands/seed_roles.py`
- **Wenn neue Modelle/Permissions hinzukommen → immer die betroffenen Rollen in `seed_roles.py` aktualisieren.**
- Rollen: Sportleiter, Ligaleiter, Ausrichter, Admin — Details in `FACHLICHKEIT.md`

### Custom Semantic Permissions (Rollendiskriminatoren)

Statt `hasGroup()` verwenden wir im Frontend immer **`hasPermission()`** — das entkoppelt UI-Logik von Gruppen-Namen und ist zukunftssicher.

| Rolle | Permission | Codename |
|---|---|---|
| Ligaleiter | `wettkampf.change_liga` | bereits existierend, nur Ligaleiter hat sie |
| Ausrichter | `wettkampf.run_wettkampftag` | Custom, in `Wettkampftag.Meta.permissions` |
| Sportleiter | `vereinsverwaltung.manage_own_verein` | Custom, in `Verein.Meta.permissions` |

**Wichtig:** Bei `!hasPermission(X)` als Ausschluss-Check — **Admin hat ALLE Permissions** inkl. Custom-Permissions. Daher nie `!hasPermission(X)` allein, sondern immer `(is_staff || !hasPermission(X))`:

```typescript
// FALSCH — Admin (is_staff) hat auch run_wettkampftag → wird ausgeschlossen:
!auth.hasPermission('wettkampf.run_wettkampftag') && ...

// RICHTIG:
(auth.user?.is_staff || !auth.hasPermission('wettkampf.run_wettkampftag')) && ...
```

### Rollen-Scoping (Backend-Helpers)

Alle Scoping-Hilfsfunktionen in `vereinsverwaltung/utils.py`:

```python
is_ligaleiter(user)          # nicht staff, hat change_liga
is_sportleiter(user)         # nicht staff, hat manage_own_verein
is_ausrichter(user)          # nicht staff, hat run_wettkampftag
verwaltete_liga_ids(user)    # set[int] — Union aus verwaltete_ligen (Liga.verantwortlicher) + co_verwaltete_ligen (Liga.co_verantwortliche, Issue #7)
ligaleiter_region_ids(user)  # set[int] — BFS über verwaltete_liga_ids(user)
sportleiter_verein_ids(user) # set[int] — user.zugeordnete_vereine
ausrichter_verein_ids(user)  # set[int] — user.zugeordnete_vereine
```

Die Zuordnung läuft immer über `Verein.mitarbeiter` (ManyToMany `zugeordnete_vereine`), nicht über `vereinsmitglied.verein`.

### Ligaleiter-Filter-Muster
Zuständigkeit für eine Veranstaltung/einen Wettkampftag ergibt sich **ausschließlich** aus der
Zuständigkeit für ihre `Liga` (`Liga.verantwortlicher` + `Liga.co_verantwortliche`) — ein eigenes
`Veranstaltung.ligaleiter`-Feld gibt es seit Issue #8 nicht mehr (wurde entfernt, war zuvor ein
redundanter, potenziell auseinanderlaufender zweiter Autorisierungs-Mechanismus). Immer
`verwaltete_liga_ids()` nutzen:

```python
# RICHTIG — filtert auf die tatsächliche organisatorische Zuständigkeit:
if is_ligaleiter(request.user):
    liga_ids = verwaltete_liga_ids(request.user)
    qs = qs.filter(liga_id__in=liga_ids)  # oder veranstaltung__liga_id__in=...

# Self-Service-Check bei Einzelobjekt-Zugriff (is_own):
is_own = v.liga_id in verwaltete_liga_ids(request.user)  # oder w.veranstaltung.liga_id / m.veranstaltung.liga_id
```

`is_ligaleiter()`, `verwaltete_liga_ids()` und `ligaleiter_region_ids()` kommen aus `vereinsverwaltung/utils.py`.

### Backend
- Permissions haben das Format `app_label.codename` (z.B. `accounts.view_report`)
- `user.get_all_permissions()` gibt alle Rechte inkl. Gruppenrechte zurück
- API-Endpoints per Decorator absichern:
  ```python
  from ninja_jwt.authentication import JWTAuth
  from ninja_extra import route
  # Nur eingeloggte User:
  @route.get('/data', auth=JWTAuth())
  # Nur Staff:
  def my_view(self, request):
      if not request.user.is_staff:
          raise HttpError(403, 'Forbidden')
  ```

### Backend-Endpoints

**accounts:**
- `POST /api/auth/login` — Login; direkter Cookie wenn kein MFA, sonst `{mfa_required, mfa_token, method}` (auth=None)
- `POST /api/auth/mfa/verify` — MFA-Code prüfen; setzt Cookie bei Erfolg (auth=None)
- `POST /api/auth/mfa/resend` — Mail-OTP erneut senden (auth=None)
- `GET /api/auth/mfa/totp` — TOTP-Status (JWTAuth)
- `POST /api/auth/mfa/totp/setup` — TOTP-Setup starten; gibt secret + QR-Code zurück (JWTAuth)
- `POST /api/auth/mfa/totp/confirm` — TOTP aktivieren mit Code (JWTAuth)
- `DELETE /api/auth/mfa/totp` — TOTP deaktivieren (JWTAuth)
- `POST /api/auth/token-refresh` — Refresh via Cookie; gibt neues `{access}` zurück + rotiert Cookie (auth=None)
- `POST /api/auth/token-logout` — löscht Refresh-Cookie (204, auth=None)
- `GET /api/auth/me` — eingeloggten User abrufen (JWTAuth)
- `PATCH /api/auth/profile` — E-Mail ändern (JWTAuth)
- `POST /api/auth/change-password` — Passwort ändern (JWTAuth, benötigt `current_password`)

**user_management:**
- `GET /api/users` — alle User auflisten (`auth.view_user` oder is_staff)
- `POST /api/users` — User anlegen (`auth.add_user` oder is_staff)
- `PATCH /api/users/{id}` — User bearbeiten: `is_staff`, `is_active`, `groups` (IDs) (`auth.change_user` oder is_staff)
- `DELETE /api/users/{id}` — User löschen, eigener Account nicht löschbar (`auth.delete_user` oder is_staff)
- `DELETE /api/users/{id}/totp` — TOTP eines Users zurücksetzen (nur is_staff)
- `GET /api/groups` — alle Rollen auflisten inkl. Berechtigungen (`auth.view_group` oder is_staff)
- `POST /api/groups` — Rolle anlegen mit Berechtigungen (`auth.add_group` oder is_staff)
- `PATCH /api/groups/{id}` — Rolle bearbeiten: Name + Berechtigungen (`auth.change_group` oder is_staff)
- `DELETE /api/groups/{id}` — Rolle löschen (`auth.delete_group` oder is_staff)
- `GET /api/permissions` — alle vergabbaren Berechtigungen auflisten (`auth.add_group` oder `auth.change_group` oder is_staff); interne Apps (admin, contenttypes, sessions) werden gefiltert

**homepage (News, Issue #97):**
- `GET /api/homepage/news?limit=` — neueste veröffentlichte Beiträge, `limit` 1–20, Default 3 (auth=None)
- `GET /api/homepage/news/alle` — alle veröffentlichten Beiträge (auth=None)
- `GET /api/homepage/news/{id}` — Detail inkl. bereinigtem Text; Zukunftsdatum → 404 (auth=None)
- `GET /api/homepage/news/verwaltung` — alle Beiträge inkl. zukünftiger (nur is_staff)
- `POST /api/homepage/news`, `PATCH /api/homepage/news/{id}`, `DELETE /api/homepage/news/{id}` (nur is_staff)
- `PATCH /api/homepage/news/{id}/bild` (multipart, Feld `bild`), `DELETE /api/homepage/news/{id}/bild` (nur is_staff)

**nachrichten (öffentlich, Issue #95):**
- `GET /api/public/zugang-anfragen/captcha` — Captcha-Challenge für die Zugangsanfrage, unabhängig von `ALLOW_REGISTRATION` (auth=None, Rate-Limit 30/10 min je IP)
- `POST /api/public/zugang-anfragen` — Ligaleiter-Zugang anfragen; System-Nachricht an alle aktiven Admins (auth=None, Captcha + Honeypot, Rate-Limit 5/Stunde je IP → 429)

### Frontend-Seiten (öffentlich, kein Login)
- `/ligen` — Kaskadierender Card-Picker durch die Liga-Hierarchie; Suche über Name + Region
- `/ligen/[liga_id]` — Liga-Hub: Tabs für Überblick, Tabelle, Ergebnisse, Statistiken
- `/ligen/[liga_id]/match/[match_id]` — Match-Detailseite: Pfeilwerte beider Teams je Satz + Schnitt
- `/vereine` — Wizard: Region-Auswahl → Vereinsliste; Freitext-Suche zeigt Regionen + Vereine
- `/vereine/[id]` — Vereins-Detailseite (Schützen-Schnitt-Tabelle, Tabellenverlauf)
- `/zugang-anfragen` — öffentliche Zugangsanfrage für künftige Ligaleiter (AuthCard-Formular mit Captcha); verlinkt von `/login` und `/register`
- `/news` — alle veröffentlichten News-Beiträge; `/news/[id]` — Artikel mit Bild
- `/einladung/[token]` — Registrierung via Einladungs-Token; lädt Vereinsname + Rolle, nimmt Username + Passwort an; funktioniert auch wenn `ALLOW_REGISTRATION=False`

### Frontend-Seiten (Login erforderlich)
- `/profile` — E-Mail + Passwort ändern, Gruppen anzeigen
- `/verwaltung` — Übersichtsseite mit Kacheln für alle Verwaltungsbereiche (Stammdaten)
  - `/verwaltung/benutzer` — Benutzerverwaltung (Tabelle + Edit-Modal), Gruppenübersicht
  - `/verwaltung/vereine` — Vereinsübersicht und Formular (`/verwaltung/vereine/[id]`, `/verwaltung/vereine/neu`)
  - `/verwaltung/mitglieder` — Vereinsmitglieder-Übersicht und Formular (`/verwaltung/mitglieder/[id]`, `/verwaltung/mitglieder/neu`)
  - `/verwaltung/ligen` — Liga-Übersicht und Formular (`/verwaltung/ligen/[id]`, `/verwaltung/ligen/neu`); inkl. Logo-Upload
  - `/verwaltung/regionen` — Logo-Verwaltung für Regionen (Staff + Ligaleiter)
  - `/verwaltung/news` — News-Verwaltung (nur Admin): Tabelle + Formular (`/verwaltung/news/[id]`, `/verwaltung/news/neu`) inkl. Artikelbild-Upload; Widget `news` wird in `/verwaltung/homepage` konfiguriert
  - `/verwaltung/veranstaltungen` — Veranstaltungs-Übersicht mit Sportjahr-Filter; Detailseite mit Wettkampftage-Verwaltung und Mannschafts-Zuordnung
- `/durchfuehrung` — Übersicht aller Wettkampftage (Wettkampfbetrieb, sichtbar für Ligaleiter + Ausrichter)
  - `/durchfuehrung/[tag_id]` — Wettkampftag-Durchführung: Startaufstellung per Drag & Drop, Spielplan generieren, PDFs drucken
  - `/durchfuehrung/[tag_id]/schusszettel/[match_id]` — Pfeilwerte für eine Begegnung eingeben

### Frontend-Store
- `auth.hasPermission('app.codename')` — prüft ein einzelnes Recht
- `auth.hasGroup('Gruppenname')` — prüft Gruppenmitgliedschaft
- `auth.user.is_staff` — prüft Django-Staff-Flag

**Template-Level Guard** (`src/lib/components/PermGuard.svelte`):
```svelte
<!-- Inhalt nur bei Berechtigung anzeigen -->
<PermGuard permission="accounts.view_report">
  <ReportTable />
</PermGuard>

<!-- Mit Fallback -->
<PermGuard group="Redakteure" fallback={noAccessSnippet}>
  <EditButton />
</PermGuard>
```

**Routen-Guard** (in `+page.svelte` oder `+layout.svelte`):
```svelte
import { goto } from '$app/navigation';
import { auth } from '$lib/stores/auth.svelte';

$effect(() => {
  if (auth.initialized && !auth.hasPermission('myapp.view_dashboard')) {
    goto('/');
  }
});
```

## Sicherheitskonventionen

### HTML-Sanitierung (WYSIWYG-Inhalte)
- **Backend:** `nh3.clean(html, tags=_ALLOWED_HTML_TAGS)` vor dem Speichern (Allowlist: `p, br, strong, em, h2, h3, ul, ol, li`)
- **Frontend:** `{@html DOMPurify.sanitize(value)}` — niemals `{@html value}` direkt auf User-generierten Inhalten

### Datei-Uploads
- **Größenlimits:** Logos max. 2 MB, Dateien max. 10 MB — im Backend per `file.size`-Check + im Frontend vor dem API-Call
- **SVG-Logos:** werden serverseitig via `cairosvg` zu PNG gerendert (`unsafe=False`, max. 1000px) — kein Script-Execution-Risiko
- **SVG in Datei-Uploads:** verboten (aus Allowlist entfernt)
- **Datei-Downloads:** immer über `/api/ligen/{id}/dateien/{id}/download` (setzt `Content-Disposition: attachment`), nie direkt über `/media/`-URL

### Django Ninja — Response-Cookies setzen
```python
from django.http import HttpResponse

@route.post('/endpoint', response=MySchema, auth=None)
def my_view(self, request, data: MySchema, response: HttpResponse):
    response.set_cookie('name', value, httponly=True, secure=not settings.DEBUG, samesite='Lax')
    return {...}
```
`response: HttpResponse` wird von Django Ninja als Spezialparameter injiziert.

### DSGVO-Anonymisierung (statt Löschen bei PROTECT)
Wenn `delete()` auf ein Objekt mit `on_delete=PROTECT`-Referenzen trifft → `ProtectedError` abfangen, Personendaten überschreiben, Objekt erhalten (historische FK-Referenzen bleiben intakt):

```python
from django.db.models import ProtectedError
try:
    obj.delete()
    return 204, None
except ProtectedError:
    obj.vorname = 'Anonym'
    obj.nachname = '[DSGVO-gelöscht]'
    obj.geburtsjahr = 1900
    obj.user = None
    # ... weitere Felder
    obj.save()
    return 200, {'status': 'anonymisiert', 'message': '...'}
```

Django Ninja unterstützt mehrere Response-Codes: `response={204: None, 200: MeinSchema}`. Frontend muss beide Fälle behandeln (204 = gelöscht, 200 + status = anonymisiert).

**Zweiter Schritt bei Vereinsmitgliedern (Issue #92):** `POST /api/mitglieder/{id}/anonymisieren` überschreibt zusätzlich Vor-/Nachname (`ANONYM_VORNAME` / `ANONYM_NACHNAME` in `vereinsverwaltung/models.py`). Status über `dsgvo_geloescht_am` / `vollstaendig_anonymisiert_am` (nicht über das Präfix der Mitgliedsnummer prüfen). Ab dem ersten Schritt sind `PATCH /api/mitglieder/{id}` und Foto-Upload mit 409 gesperrt. Details siehe `FACHLICHKEIT.md` (DSGVO-Löschregel).

### Rate-Limiting (Django Cache)
```python
from django.core.cache import cache

def _check_rate_limit(request, key_prefix, max_attempts, window_seconds):
    ip = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() or request.META.get('REMOTE_ADDR')
    key = f'{key_prefix}:{ip}'
    if cache.get(key, 0) >= max_attempts:
        raise HttpError(429, 'Zu viele Versuche.')

def _record_failure(request, key_prefix, window_seconds):
    ip = ...
    key = f'{key_prefix}:{ip}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window_seconds)
```
Cache via `settings.CACHES` konfigurierbar (LocMemCache default, Redis/Memcached in Prod).

## Security Rules (non-negotiable)

Diese Regeln gelten für JEDEN generierten Code ohne Ausnahme. Bei Unsicherheit
lieber nachfragen als eine unsichere Implementierung vorschlagen.

- **Kein Raw-SQL** — ausschließlich Django ORM oder parametrisierte Queries
- **Keine Secrets im Code** — SECRET_KEY, Passwörter, API-Keys gehören in `.env`, nie in den Code oder Kommentare
- **Jeder neue API-Endpoint** braucht explizit `auth=JWTAuth()` — niemals vergessen
- **Berechtigungsprüfung** vor jedem Datenzugriff — `is_staff` oder Permission-Check
- **Pydantic-Schemas** für alle Benutzereingaben auf Django-Seite — keine ungefilterten Daten
- **CORS** nie auf `*` setzen — nur explizite Origins in `CORS_ALLOWED_ORIGINS`
- **MFA-Pflicht** darf nicht umgangen werden — kein Endpoint darf den MFA-Schritt überspringen
- **IDOR verhindern** — bei Objektzugriffen immer prüfen ob der anfragende User der Eigentümer ist
- **`DEBUG=True`** niemals in produktionsrelevantem Code vorschlagen
- **Passwörter** nur mit Django's `make_password` / `check_password` — niemals selbst hashen

Nach jeder Implementierung: Rufe den @security Subagenten auf um die Änderungen zu prüfen. — frage nach, ob das Feature umgesetzt ist und jetzt die Security Analyse stattfinden soll.

## Lizenz-Compliance

Dieses Projekt wird unter der **MIT-Lizenz** veröffentlicht. Beim Schreiben von Code — auch beim Übernehmen von Vorschlägen aus Dokumentation, Stack Overflow, anderen Repos oder sonstigen externen Quellen — gilt:

- **Keine Code-Snippets aus copyleft-lizenzierten Quellen** (GPL, LGPL, AGPL, SSPL, CC-BY-SA, EUPL) wörtlich oder nahezu wörtlich übernehmen — das kollidiert mit der MIT-Veröffentlichung.
- Bei Unsicherheit über die Lizenz einer Quelle: eigenständig neu implementieren statt kopieren, oder nachfragen statt zu raten.
- Der CI-Job `security-scan` (`trivy fs --scanners ...,license --license-full`) prüft das automatisch bei jedem PR — schlägt er wegen eines Lizenz-Fundes fehl, ist das ein Signal, den betroffenen Code zu ersetzen, nicht den Scan zu umgehen.

**`.trivyignore` (Repo-Root):** Enthält befristete Ausnahmen (`exp:`-Datum) für CVEs, die nicht aus `requirements.txt`/`package-lock.json` stammen, sondern aus dem Docker-Basisimage selbst (z.B. `python:3.14-slim` bringt veraltetes `setuptools` + pip-vendortes `msgpack` mit — Stand 2026-08-09 auch nach `pip install --upgrade pip setuptools` im Dockerfile nicht behoben). Ausnahmen dort **nur** für Fälle eintragen, die im eigenen Code/Lockfile nicht fixbar sind — niemals als Abkürzung für einen echten Fund in eigenen Dependencies. Nach Ablauf des `exp:`-Datums schlägt die Pipeline wieder an; dann neu bewerten (Basisimage aktualisiert? Workaround gefunden?) statt Datum nur zu verlängern.

## Working with OpenCode

- Whenever a conversation surfaces information useful for this file, update `AGENTS.md` immediately without waiting to be asked.
- **Fachliche Informationen** (Domänenregeln, Berechnungslogik, Exportformate, Prozessbeschreibungen) gehören in **[FACHLICHKEIT.md](FACHLICHKEIT.md)** — dort automatisch ergänzen, sobald sie im Chat auftauchen.
- **Planung vor Umsetzung:** Vor jeder Implementierung zuerst kurz und knapp erklären, wie die Umsetzung geplant ist. Erst nach ausdrücklicher Genehmigung beginnen.
- **Security-Review nach jeder Umsetzung:** Nach dem Implementieren eines Features den @security Subagenten aufrufen oder `/security-check` ausführen — frage nach, ob das Feature umgesetzt ist und jetzt die Security Analyse stattfinden soll.
- **Ticket-Label nach Umsetzung:** Ist ein GitHub-Issue umgesetzt (Implementierung fertig, Abschluss-Kommentar geschrieben), setze am Issue selbst das vorhandene Label `IN REVIEW` — `gh issue edit` ersetzt die Label-Liste, also bestehende Labels (z. B. `AI-GEN`, `FEATURE`) mitgeben. Gilt für `/work-on`, `/triage-and-fix` und jede andere ticketbezogene Umsetzung; nicht für „In Bearbeitung"-Zwischenstände. Schließen (`state_event: close`) bleibt Sache des Nutzers nach dem Merge; den Hinweis „bitte manuell auf In Review setzen" nicht mehr geben.

**`/security-check`** ruft den `security`-Subagenten (Built-in) auf. Dieser prüft **nicht nur den letzten Commit**, sondern alle Änderungen seit dem letzten Review: Diff-Bereich = lokaler Git-Tag `security-reviewed..HEAD` (Fallback bei fehlendem Tag: Merge-Base zu `main`) plus uncommitted Changes. Nach dem Review setzt der Subagent den Tag per `git tag -f security-reviewed HEAD` neu — rein lokal, wird nicht gepusht. Fehlt der Tag (z.B. nach frischem Checkout), umfasst der erste Review entsprechend mehr Commits.

## Teststrategie & Umgang mit Tests

Bestehende Test-Dateien (Backend, Frontend-Unit **und** E2E/Playwright) sind **schreibgeschützt** und dürfen nicht eigenständig verändert werden.

- **Bricht eine Systemänderung einen bestehenden Test**, muss das zuerst mit dem User erörtert und eine Genehmigung eingeholt werden — bevor der Test angefasst wird. Gilt gleichermaßen für Backend-, Frontend-Unit- und E2E-Tests.
- **Niemals um einen Test herumarbeiten**, um ihn grün zu halten (z.B. Rückgabeformat still anpassen, Funktion umbenennen ohne inhaltliche Notwendigkeit). Ein brechender Test ist ein Signal, kein Hindernis.
- **Neue Tests für neue Features** sind erwünscht und dürfen ohne Rückfrage erstellt werden.
- **Ändert ein Feature einen bestehenden User-Flow** (neue/geänderte Formularfelder, andere Navigation, neue Buttons in einer bereits per E2E abgedeckten Seite), **muss der betroffene E2E-Test mit angepasst werden** — nicht nur Backend-/Unit-Tests. Für bestehende Specs gilt dieselbe Genehmigungspflicht wie oben; neue Specs bzw. neue Schritte in neuen Flows dürfen ohne Rückfrage ergänzt werden.
- Ist eine Umstrukturierung sinnvoll, die einen Test veralten lässt → lieber erörtern als einen Workaround bauen.

## Internationalisierung (i18n)

- Bibliothek: **svelte-i18n** (Runtime-basiert, Svelte Store `$_`)
- Sprachen: **DE** und **EN** (leicht erweiterbar)
- Übersetzungsdateien: `frontend/src/lib/i18n/en.json` und `de.json`
- Setup-Modul: `frontend/src/lib/i18n/index.ts` — `setupI18n()` wird in `+layout.ts` (nicht `.svelte`) aufgerufen, danach `await waitLocale()` um Hydration-Fehler zu vermeiden
- Sprachpersistenz: `localStorage` (`locale`-Key), wird in `setupI18n()` wiederhergestellt
- Kein URL-Routing (`/de/`, `/en/`) — Sprachumschalter (DE | EN) sitzt in der Navbar
- Fehlermeldungen: Translation Keys statt fester Strings; API-Detail-Meldungen vom Backend werden direkt angezeigt (kein Frontend-i18n)
- Neue Übersetzungen immer in **beide** JSON-Dateien eintragen

## Styleguide

Der vollständige Design- und Anwendungsstyleguide liegt unter **`styleguide.md`** im Repo-Root. Die folgenden Kern-Konventionen gelten für Bootstrap 5:

### Button-Farben (Bootstrap-Mapping)
| Bedeutung                               | Bootstrap `color` | Icon-Richtlinie          |
| --------------------------------------- | ----------------- | ------------------------ |
| Erstellen / Neu / Speichern             | `success`         | `plus-lg`, `floppy`      |
| Löschen / Entfernen                     | `danger`          | `trash`                  |
| Abbrechen / Zurück                      | `secondary`       | `x-lg`, `arrow-left`     |
| Navigation / Download / Standard-Aktion | `primary`         | `pencil`, `arrow-right`  |
| Warnung / Hilfe                         | `warning`         | `question-circle`        |

### Typografie
- **Poppins** (Semibold) für Überschriften und Buttons
- **Bitter** (Regular) für Fließtext und Labels
- Fonts liegen lokal vor (kein Google Fonts CDN)

### Tabellen
- Tabellen sollen gestreift sein (`table-striped`) und hover-Effekt haben (`table-hover`)
- Für die Streifenfarbe soll der Bootstrap-Standard genutzt werden (kein Custom-CSS nötig)

### Feedback / Farb-Semantik
- Grün = Erfolg / Hinzufügen
- Rot = Fehler / Löschen
- Gelb/Gold = Warnung / Hilfe
- Blau = Standard-Aktion / Navigation

### Sprache / Ansprache
- Nutzer werden mit **„Du"** angesprochen (auch in Fehlermeldungen und Labels)

## Frontend component conventions

- **Sveltestrap first**: Use Sveltestrap components (`Navbar`, `Button`, `Card`, `Alert`, `Form`, `Spinner`, …) — never plain HTML if a Sveltestrap equivalent exists
- **Bootstrap utilities**: Use Bootstrap utility classes (`d-flex`, `w-100`, `text-muted`, `mt-3`, …) for layout and spacing
- **Custom CSS only as last resort**: `<style>` blocks only for things Bootstrap cannot express (e.g. `min-height: calc(100vh - 56px)`)
- **Bootstrap Icons**: Use Sveltestrap `<Icon name="…" />` (requires `bootstrap-icons` package, already installed)
- **Reusable components** live in `src/lib/components/`:
  - `FormField.svelte` — `FormGroup` + `Label` + icon-prefixed `input.form-control`; props: `id`, `label`, `type`, `value` (bindable), `placeholder`, `required`, `autocomplete`, `icon`
  - `AuthCard.svelte` — centered Card layout for login/register; prop: `title`, snippet: `children`
  - `PermGuard.svelte` — renders children only if permission/group check passes; props: `permission`, `group`, snippet: `fallback`
  - `DataTable.svelte` — generic sortable/filterable/paginated table; props: `data: T[]`, `columns: Column[]`, `sortable`, `filterable`, `paginated`, `pageSize` (all default `true`/`10`); snippets: `cell(row, key)` for custom cell rendering, `actions(row)` for actions column; exports `Column` type

## Code conventions

- Frontend uses **Svelte 5 runes** (`$state`, `$derived`, `$effect`) — do not use legacy stores or `writable()`
- Svelte files are forced into runes mode globally via `svelte.config.js`
- Prettier: tabs, single quotes, 100-char line width (configured in `frontend/.prettierrc`)
- German locale and `Europe/Berlin` timezone are set in Django settings