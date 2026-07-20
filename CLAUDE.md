# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) and OpenCode when working with code in this repository. `AGENTS.md` ist ein Symlink auf diese Datei — `CLAUDE.md` ist die kanonische Quelle, es gibt also nur eine Stelle zum Pflegen und beide Tools sehen immer denselben Inhalt.

## Feature-Workflow

**Ablauf pro Feature:**
1. **Fachliche Analyse:** Kläre die Geschäftsregeln, Berechnungen oder Validierungen anhand von `FACHLICHKEIT.md` und der Anwenderdokumentation (siehe unten). Sollte etwas unklar sein, frage nach.
2. **Frontend First (SvelteKit):** Implementiere das Feature im SvelteKit-Frontend. Definiere die TS-Interfaces so, wie das Frontend sie idealerweise verarbeiten kann.
3. **Backend Contract (Pydantic):** Erstelle in Django die Pydantic-Schemas (`schemas.py`), die exakt auf die TS-Interfaces des Frontends mappen.
4. **Backend Implementation (Django-Ninja):** Implementiere den API-Endpunkt (`api.py`) inkl. Business-Logik in modernes Python/Django.

## Git-Workflow (Branch-Schutz)

**Der `main`-Branch ist geschützt.** Direkte Commits oder Pushes auf `main` sind verboten — alle Änderungen laufen ausschließlich über Pull Requests.

**Vor jeder Arbeit prüfen:**
1. `git branch --show-current` ausführen — bin ich auf `main`?
2. Falls ja: **sofort stoppen** und einen neuen Feature-Branch erstellen (`git checkout -b feature/<beschreibung>`).
3. Niemals `git push origin main` oder `git commit` auf `main` ausführen.

**Ablauf:**
- Feature-Branch von `main` abspalten → dort committen → PR erstellen → Review → Merge.
- Nach dem Merge: lokalen Branch aufräumen, `main` pullen.

### Sammelbranch für mehrere kleine Issues am selben Tag

Wenn an mehreren kleinen/unabhängigen Issues an einem Tag gearbeitet wird, kann ein
**Sammelbranch** (`sammel/YYYY-MM-DD`, von `main` abgespalten) als Zwischenebene dienen:

1. `sammel/YYYY-MM-DD` von `main` abzweigen (kein Push nötig, bis der erste Feature-Branch fertig ist).
2. Für jedes Issue einen eigenen Feature-Branch **vom Sammelbranch** abzweigen, dort committen, PR **in den Sammelbranch** (nicht `main`) erstellen und mergen.
3. Ist der Tag/das Bündel fertig, den Sammelbranch per PR nach `main` mergen.
4. **Security-Review erst vor diesem letzten Merge (Sammelbranch → `main`)**, nicht vor jedem einzelnen Feature-Branch-Merge in den Sammelbranch — sonst müsste dieselbe Änderung mehrfach geprüft werden.

Für ein einzelnes, in sich abgeschlossenes größeres Feature (z. B. ein Epic mit mehreren
technisch zusammenhängenden Teil-Issues wie #98–#104) reicht weiterhin ein einzelner
Feature-Branch direkt von `main` — der Sammelbranch lohnt sich nur, wenn mehrere
**unabhängige** kleine Tickets gebündelt werden sollen.

## Fachliche Domänenlogik

→ **Siehe [`FACHLICHKEIT.md`](./FACHLICHKEIT.md)** für Rollen, Geschäftsregeln, Schlüsselentitäten und offene Features.
Diese Trennung hält CLAUDE.md schlank. Bei fachlichen Fragen immer zuerst dort nachschlagen.

## Fachliche Dokumentation & Vorgehen bei Unklarheiten

- **Fachliche Dokumentation:** Die offizielle Anwenderdokumentation liegt unter `https://docs.bsapp.de/books/funktionen-der-app`. Das Buch ist der Hauptmenü Punkt und die Seiten sind die Funktionen.
- **Anweisung:** Wenn ich dir ein Feature nenne, greife auf diese Dokumentation zu, um die fachliche Logik und die Erwartungshaltung des Nutzers zu verstehen.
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
```

API docs (Swagger UI): `http://localhost:8000/api/docs`

**`npm install` mit `@pdfme/*`-Paketen:** `@pdfme/ui` zieht intern React + Ant Design (antd, @dnd-kit, form-render, react-dom) als reguläre Dependencies — der Designer rendert isoliert in seinem eigenen Container-Div, kein Leak in Svelte-Code. Ein Konflikt zwischen zwei antd-Major-Versionen (@dnd-kit will React 19, andere @pdfme/ui-interne Pakete wollen React 16) lässt npms Standard-Resolver in stundenlangem Backtracking hängen (beobachtet: >30 Min ohne Konvergenz; im Forgejo-CI-Runner ohne Cache-Treffer führte das faktisch zu einem hängenden `npm ci`-Schritt, Issue-Kontext Epic #70). Deshalb steht `legacy-peer-deps=true` in `frontend/.npmrc` — gilt automatisch für jeden `npm install`/`npm ci`-Aufruf (lokal, CI, Docker-Build), ohne dass der Flag manuell mitgegeben werden muss. Mit passendem Lockfile dauert ein `npm ci` dann nur Sekunden, da nichts neu aufgelöst wird.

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
- **Neues Feld in einem geteilten TS-Interface (`User`, `Veranstaltung`, ...):** optional (`feld?: Typ`) deklarieren, nicht required — bestehende (schreibgeschützte) Test-Mocks kennen das neue Feld noch nicht und würden sonst mit einem Type-Error brechen (`npm run check`). Beobachtet bei `Veranstaltung.standard_vorlagen` (Issue #95) und `User.benachrichtigungsintervall` (Issue #104).
- **`<select bind:value>` bei mehreren Optionen in Tests:** happy-dom unterstützt die `:checked`-CSS-Pseudoklasse für `<option>` nicht. Sveltes `bind:value`-Mechanismus für `<select>` (`bind_select_value` im kompilierten Output) ermittelt die ausgewählte Option intern über `select.querySelector(':checked')` — liefert das `null`/`undefined`, fällt der Mechanismus **immer auf die erste nicht-deaktivierte Option zurück**, unabhängig von der tatsächlichen Auswahl per `user.selectOptions()`/`fireEvent.change()`. In echten Browsern funktioniert `bind:value` einwandfrei — nur happy-dom ist betroffen. Betrifft **nicht** Selects mit nur einer echten Auswahloption (Test läuft dann zufällig grün, da erste = gewählte Option zusammenfallen). Workaround (bereits etabliert in `PublicFinalBaum.svelte`, übernommen in `profile/+page.svelte` und `nachrichten/neu/+page.svelte`): natives `<select value={...} onchange={...}>` statt `bind:value` verwenden, den neuen Wert im `onchange`-Handler aus `e.currentTarget.value` lesen. Bei neuen Mehrfach-Options-Selects mit Test-Interaktion **immer mit mind. 2 echten Optionen testen** (nicht nur 1) und explizit die zweite/nicht-erste Option auswählen, um eine zufällig grüne, aber falsch-positive Testfeststellung zu vermeiden.
- **`DOMPurify.sanitize()` in Tests (happy-dom):** Ab DOMPurify **3.4.8** (Fix für CVE-2026-47423) nutzt die Bibliothek intern einen Script-Entfernungs-Mechanismus, den happy-dom nicht abbildet — `DOMPurify.sanitize('<p>x</p><script>...</script>')` liefert unter happy-dom das `<script>`-Tag unverändert zurück (nicht ausgeführt, aber im DOM vorhanden), während jsdom und echte Browser (verifiziert mit headless Chrome) korrekt sanitieren. **Kein reales Sicherheitsproblem**, rein eine Testumgebungs-Lücke. Betroffene Tests (aktuell `WidgetTextBlock.test.ts`, Issue #123) laufen über eine separate Config `frontend/vitest.jsdom.config.ts` (environment `jsdom` statt `happy-dom`) — `npm test`/`npm run test:coverage` führen beide Configs nacheinander aus (siehe `package.json`). Bei neuen Komponenten-Tests, die `{@html DOMPurify.sanitize(...)}`-Stripping direkt prüfen (nicht nur den durchgelassenen Inhalt), diese Datei in `vitest.jsdom.config.ts` mit aufnehmen statt den Test unter happy-dom laufen zu lassen.
- **Ein `$effect`-Retrigger-Bug (ungewollt getrackte Dependency, siehe „$effect mit async Funktionsaufruf und `untrack()`" weiter unten) lässt sich mit dem Standard-Auth-Mock NICHT reproduzieren.** Die übliche Konvention mockt `$lib/stores/auth.svelte` als **Plain-Object** (`vi.hoisted(() => ({ accessToken: 'token', ... }))`) — das ist kein `$state`-proxytes Objekt, eine Mutation daran (`mockAuth.accessToken = 'neu'`) löst in der getesteten Komponente **überhaupt keine** Reaktivität aus, unabhängig davon ob der Bug vorhanden ist oder nicht (falsch-grüner Test). Für einen Regressionstest, der genau diese Effect-Retrigger-Klasse von Bugs prüft, stattdessen einen **reaktiven** Mock mit echten `$state`-Feldern verwenden — das erfordert eine eigene `.svelte.ts`-Mockdatei (nur `.svelte`/`.svelte.js`/`.svelte.ts`-Dateien werden von `@sveltejs/vite-plugin-svelte` für Runen kompiliert, eine normale `.test.ts`-Datei kann kein `$state` deklarieren):
  ```ts
  // tests/mocks/authReactive.svelte.ts
  class ReactiveAuthMock {
  	accessToken = $state('token');
  	// ...weitere Felder
  }
  export const reactiveAuthMock = new ReactiveAuthMock();
  ```
  Im Test per `vi.mock('$lib/stores/auth.svelte', async () => { const { reactiveAuthMock } = await import('../mocks/authReactive.svelte'); return { auth: reactiveAuthMock }; })` einbinden (dynamischer Import in der Factory nötig, ein normaler Top-Level-Import kollidiert mit Vitests Hoisting von `vi.mock`). Etabliert in `tests/routes/schusszettel-token-refresh.test.ts` (Issue #134) — Test schlägt ohne den Fix nachweisbar fehl (Call-Count 2 statt 1) und dient als Vorlage für ähnliche Reaktivitäts-Regressionstests.

## E2E-Tests (Playwright)

**Struktur:** `frontend/tests/e2e/` — `*.spec.ts` (Testfälle), `pages/*.ts` (Page Objects pro Route/Feature), `fixtures/` (`auth.ts` mit `authedPage`-Fixture via UI-Login als `e2e_user`, `test-data.ts` mit Konstanten aus den Seed-Commands). Läuft gegen den echten Docker-Stack (`docker-compose.test.yml`, siehe `.forgejo/workflows/e2e.yml`), nicht gegen Mocks — daher decken diese Tests auch Backend-Contract-Fehler auf, die Vitest/Component-Tests nicht sehen.

**Bei jeder Frontend-Änderung, die eine bestehende Seite betrifft (neues Markup, geänderte IDs/Selektoren, geänderter Flow), immer prüfen ob ein Page Object (`pages/*.ts`) oder Spec darauf zugreift — Page Objects verstecken den Bruch vor `npm run check`/Vitest, er zeigt sich nur in Playwright.** Konkret passiert bei Issue #122/#132 (Chips-UI für Mehrfachempfänger): `/nachrichten/neu` zeigt für User mit `canMultiRecipient` (Staff oder `wettkampf.change_liga`) ein `#empfaenger-hinzufuegen`-Select + Chips statt des einfachen `#empfaenger`-Selects — `NachrichtenPage.ts` kannte nur Ersteres, `nachrichten.spec.ts` lief 30s in den Timeout (`e2e_user` ist Superuser → immer im Chips-Zweig). Fix: Page Object um `addChip()`/`chip()`/`removeChip()` erweitert, plus neuer Testfall, der Chip hinzufügen/entfernen/erneut hinzufügen vor dem Senden abdeckt.

**Neue/geänderte Features brauchen eigene E2E-Abdeckung**, nicht nur den Happy-Path des ursprünglichen Flows — bei neuer UI-Interaktion (Chips, Modals, Mehrfachauswahl) mindestens einen Testfall, der die Interaktion selbst prüft (hinzufügen/entfernen/Fehlerfall), nicht nur das Endergebnis.

Lokal reproduzieren (ohne CI-Netzwerk-Klimmzüge, `localhost` reicht):
```bash
docker compose -f docker-compose.test.yml up -d --build --wait
docker compose -f docker-compose.test.yml exec -T app python manage.py seed_testdata
docker compose -f docker-compose.test.yml exec -T app python manage.py seed_e2e_user
cd frontend && PLAYWRIGHT_BASE_URL=http://localhost:8000 CI=true npx playwright test
docker compose -f docker-compose.test.yml down -v
```

## Backend Testing

**Ziel:** ≥ 70% Gesamt-Abdeckung (CI-Schwelle `--fail-under=70`, Stand 2026-06-08; war zwischenzeitlich auf 85% bei strengerer Schwelle 80%, aber neue Module wie `einstellungen`/`homepage`/`print_views`/`public_api`/`extern_api` wuchsen schneller als die Testsuite — Schwelle wurde abgesenkt, um die Pipeline grün zu halten, statt Tests künstlich zu erzwingen). Seed-/Dev-Tool-Management-Commands (`*/management/commands/seed_*.py`) werden per `--omit` aus der Coverage-Messung ausgeschlossen, da sie reine Einmal-Skripte ohne Fachlogik sind.

**Bekannte Coverage-Lücken** (Kandidaten für künftige Test-Ergänzungen): `wettkampf/print_views.py` (~10%, WeasyPrint-PDF-Rendering), `wettkampf/public_api.py` (~26-50%), `wettkampf/extern_api.py` (~36-56%).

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

- **`setUp()` vermeidet User-Kollisionen:** Wenn `setUp()` bereits `self.staff = self.make_staff()` anlegt, muss `make_veranstaltung` mit `ligaleiter=self.staff` aufgerufen werden — sonst versucht der Helper einen zweiten User namens 'staff' anzulegen → IntegrityError.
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
- `backend/nachrichten/` — Messaging-System (Issue #96, #98–#104): `models.py` (`Nachricht` mit Threading via `parent`/`antworten` und Broadcast-Fan-out via `broadcast_gruppe`; `Benachrichtigungseinstellung` je User), `utils.py` (`kann_nachricht_senden_an`, `sportleiter_der_veranstaltung`, `ligaleiter_optionen_fuer` — Berechtigungsmatrix, baut auf den Scoping-Helpern aus `vereinsverwaltung/utils.py` auf), `api.py` (`NachrichtController`), `tasks.py` (Huey-Tasks für Sofort-/Digest-Benachrichtigungen). Siehe FACHLICHKEIT.md für die Berechtigungsmatrix.

**New Django app convention:** When adding a new top-level `/api/` resource, create a new Django app (`__init__.py`, `schemas.py`, `api.py`), register its controller in `backend/api.py`. `apps.py` is optional — only needed for signals or custom `ready()` hooks.

**Django Ninja / ninja-extra — Routen-Reihenfolge:** Ein Literal-Path (z.B. `POST /broadcast`) muss **vor** einem parametrisierten Pfad derselben Methode (z.B. `POST /{id}` — betrifft aber auch andere HTTP-Methoden auf demselben Pfad-Segment) innerhalb desselben Controllers deklariert werden. Ninja-extra registriert `/{id}` ohne Typ-Constraint als generisches Muster (`<id>`, kein `<int:id>`), das auch nicht-numerische Literal-Segmente wie `broadcast` matcht — steht die parametrisierte Route zuerst im Code, liefert der spätere Literal-Pfad einen 405 statt erreicht zu werden. Bestehende Beispiele: `list_sportjahre` vor `get_veranstaltung` in `VeranstaltungController`, `create_broadcast` vor `get_nachricht` in `NachrichtController` (Issue #99). Bei einem 405 auf einem eigentlich korrekt registrierten Endpoint immer zuerst die Deklarationsreihenfolge im Controller prüfen.

**Projekt-weite Utility-Module** (kein eigener Django-App-Kontext, liegen direkt in `backend/backend/`, analog zu Djangos Settings/URLs):
- `backend/backend/request_utils.py` — `get_client_ip()` für IP-basiertes Rate-Limiting
- `backend/backend/mail_utils.py` — `send_mail_rate_limited()`, siehe „Mail-Versand & Rate-Limiting" weiter unten

**Django ORM — Kind-Datensätze ersetzen:** Wenn ein Endpoint "alle Kind-Objekte eines Elternobjekts neu setzen" implementiert (z.B. alle Passen eines Matches), immer `filter(...).delete()` + `create()` verwenden — **niemals `update_or_create()`**. `update_or_create` löscht keine alten Einträge und akkumuliert veraltete Datensätze.

**Django ORM — Constraints bei Regeländerungen:** Wenn eine Eindeutigkeitsregel auf Applikationsebene entfernt wird (z.B. `if ... exists(): raise HttpError(409)`), immer auch `class Meta: constraints` im betroffenen Model prüfen. DB-Level-`UniqueConstraint` separat entfernen + `makemigrations` + `migrate` — sonst `IntegrityError` trotz entferntem App-Check.

**Django Admin vs. Frontend:** Django Admin (`/admin/`) ist nur für reine Admin-Stammdaten gedacht, die ausschließlich von der Rolle „Admin" gepflegt werden und kein eigenes Frontend brauchen (z. B. `Region`). Alle anderen Modelle — also alles was normale Benutzer, Vereinsverantwortliche oder andere Rollen verwalten — müssen vollständig über das SvelteKit-Frontend verwaltbar sein. Kein „ich mach das schnell im Admin" als Ersatz für fehlendes Frontend.

### Druckvorlagen (PDFme)

Alle PDF-Dokumente (Rückennummern, Lizenzen, Setzliste, Bogenkontrollliste, Meldezettel, Ergebnisliste, Schusszettel, Urkunde) laufen über eine gemeinsame, clientseitige PDF-Engine (`@pdfme/generator`) statt serverseitigem Rendering (WeasyPrint wurde in Epic #70, Issue #74-#83, vollständig abgelöst und aus den Dependencies entfernt). Das Muster für einen **neuen** Dokumenttyp:

1. **Model:** neuen Wert in `DruckVorlage.DokumentTyp` (`wettkampf/models.py`) ergänzen + Migration.
2. **Migrations-Flag:** neuen Typ zu `_PDFME_DOKUMENTE` in `wettkampf/api/_constants.py` hinzufügen (gated beide generischen Scaffold-Endpoints).
3. **Merge-Daten-Funktion:** `_<typ>_druckdaten(wtag)` in `wettkampf/api/druckvorlage.py` — liefert eine flache Liste von Dicts (ein Dict pro PDF-Seite), keine verschachtelten Strukturen. Shared-Helper (`_load_wtag_context`, `_load_mannschaften`, `_load_matches`, `_logo_base64`, `_lizenznummer`) liegen in `wettkampf/print_views.py`. Dispatch-Zweig in `DruckdatenScaffoldController.get_druckdaten` (wettkampftag-scoped) und optional `MannschaftController.get_mannschaft_druckdaten` (mannschaft-scoped, nur falls für den Typ sinnvoll) ergänzen.
4. **Zugriffskontrolle:** Standard-Gate ist `wettkampf.view_wettkampftag` (deckt auch Sportleiter ab). Braucht ein Dokumenttyp eine engere Einschränkung (z.B. nur Ligaleiter/Admin/Ausrichter, kein Sportleiter — siehe Urkunde, Issue #82), zusätzlich `wettkampf.view_druckvorlage` im jeweiligen Dispatch-Zweig prüfen, statt einer neuen Custom-Permission oder Gruppen-Namen-Prüfung.
5. **Seed-Vorlage:** Eintrag in `DOKUMENTE` (`management/commands/seed_druckvorlagen.py`) mit einer `_<typ>_template()`-Funktion, die das PDFme-`schemas`-Array baut.
6. **Frontend:** Typ zum `DokumentTyp`-Union (`src/lib/api/druckvorlagen.ts`) hinzufügen, Platzhalter-Katalog-Eintrag in `src/lib/pdf/placeholders.ts`, Druck-Button + `DruckModal` in der passenden Seite verdrahten.

**Wichtige PDFme-Eigenheiten** (empirisch ermittelt, siehe Issue #77-#82 für Details):
- Die tatsächliche Zeilenhöhe einer `table`-Schema kommt vom Zell-`padding` (`headStyles`/`bodyStyles`), **nicht** von der deklarierten `height` — letztere ist nur ein Layout-Hinweis für die Positionierung nachfolgender Elemente.
- Dynamische Tabellen rücken automatisch nachfolgende, **direkt darunter gestapelte** Elemente nach, wenn die tatsächliche Zeilenzahl von der deklarierten Höhe abweicht. Dieser Nachrück-Effekt gilt **nicht** zwischen nebeneinander liegenden (unabhängigen) Tabellen — wächst eine davon unerwartet (z.B. durch Zeilenumbruch bei zu schmaler Spalte), kann sie eine Nachbar-Tabelle überlappen, ohne dass PDFme das verhindert.
- `columnStyles` unterstützt nur `alignment` pro Spalte — keine per-Spalte Schriftgröße oder Rahmenbreite. Für z.B. dickere Trennlinien zwischen Spaltengruppen zusätzliche `line`-Elemente über die Tabelle legen.
- `table`-Köpfe unterstützen keine Rowspan/Colspan (nur eine Kopfzeile).
- `generate()` ist ein langer, rein synchroner Aufruf ohne interne await-Punkte — bei vielseitigen Dokumenten (z.B. Schusszettel, bis zu 28 Seiten) blockiert das den Main-Thread spürbar. Läuft daher in einem Web Worker (`src/lib/pdf/generate.worker.ts`), mit Fallback auf direkten Aufruf, wenn `Worker` nicht verfügbar ist (Tests/SSR).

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

**Svelte 5 — `$effect` mit async Funktionsaufruf und `untrack()`:** Ruft ein `$effect` eine `async function` auf (z.B. `load()`), werden **alle** reaktiven Lesezugriffe, die synchron vor dem ersten `await` in dieser Funktion passieren, als Abhängigkeit **dieses Effects** getrackt — auch wenn sie lexikalisch außerhalb des Effect-Bodys stehen (z.B. `auth.accessToken` am Anfang von `load()`). Ändert sich so ein ungewollt getrackter Wert später (z.B. `auth.accessToken` nach einem automatischen Token-Refresh), feuert der Effect erneut — bei einer Lade-Funktion, die selbst wieder API-Calls mit `auth.accessToken` macht, entsteht eine **Endlosschleife mit 100% CPU**, ohne offensichtlichen Fehler in der Konsole (gefunden in `DruckModal.svelte`, Issue #75). Immer `untrack(() => load())` verwenden, wenn ein Effect eine async Funktion mit Seiteneffekt-Lesezugriffen aufruft und nur auf explizit referenzierte Werte (`void dep1; void dep2;`) reagieren soll:
```svelte
$effect(() => {
	if (open) {
		void dokumentTyp; // bewusste Abhängigkeit
		void scope;        // bewusste Abhängigkeit
		untrack(() => load()); // load() liest auth.accessToken etc. — nicht tracken
	}
});
```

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

**Gunicorn-Timeout (`entrypoint.sh`):** `--timeout 30` (Gunicorn-Default). Bis Epic #70 (Issue #74-#83) lief PDF-Generierung serverseitig über WeasyPrint und war CPU-bound genug, um bei vielen Seiten den Default-Timeout zu reißen — daher stand hier früher `--timeout 120`. Seit der Migration auf PDFme (siehe „Druckvorlagen (PDFme)" weiter unten) läuft die PDF-Erzeugung vollständig clientseitig im Browser; der Server liefert nur noch Merge-Daten-JSON, wodurch der erhöhte Timeout nicht mehr gebraucht wird.

**`ALLOW_REGISTRATION`** (default `False`) is read by Django at runtime and exposed via `GET /api/config` so the frontend can show/hide the Register link without a rebuild.

### Forgejo Actions (act_runner) — Docker-Compose-Sidecar-Netzwerk (Issue #21)

Bei `runs-on: ubuntu-latest` läuft der Job selbst (act_runner, Docker-Executor) in einem **eigenen Container** auf einem pro Lauf generierten Netzwerk (`WORKFLOW-<id>`). Startet ein Workflow-Schritt darin `docker compose up` (z.B. `docker-compose.test.yml` für die E2E-Tests), erzeugt Compose dafür ein **komplett getrenntes** Netzwerk (`<projekt>_default`, i.d.R. `<repo-verzeichnisname-lowercase>_default`). Ein `ports: "8000:8000"` im Compose-Service veröffentlicht den Port nur auf dem Docker-**Host**, nicht im Job-Container — ein nachfolgender Schritt, der den Service über `http://localhost:8000` anspricht (z.B. Playwright), scheitert dadurch mit `net::ERR_CONNECTION_REFUSED`, obwohl `docker compose up --wait` den Container zuvor korrekt als „Healthy" meldet und `docker compose exec` (nutzt die Docker-API direkt, kein Netzwerk-Pfad) klaglos funktioniert — das verschleiert die Diagnose, da Healthcheck und Seed-Schritte grün sind.

**Fix:** Den Job-Container nach `docker compose up` explizit dem Compose-Netzwerk beitreten lassen und den Service danach über seinen **Compose-Servicenamen** (nicht `localhost`) ansprechen:
```yaml
- name: Job-Container ans Compose-Netzwerk anhängen
  run: docker network connect liga_default "$(hostname)"
# ...
env:
  PLAYWRIGHT_BASE_URL: http://app:8000   # statt http://localhost:8000
```
`$(hostname)` liefert innerhalb eines act_runner-Jobschritts zuverlässig die eigene Container-ID (Docker setzt `/etc/hostname` beim Erzeugen des Containers), der Docker-Socket ist im Job-Container gemountet (sonst würde `docker compose` selbst schon fehlschlagen). Siehe `.forgejo/workflows/e2e.yml`.

**Ursache gefunden — Chromium hängt bei einlabeligen (punktlosen) Hostnamen im Multi-Netzwerk-Setup:** Nach dem `docker network connect` löste DNS für `app` zuverlässig auf und `curl http://app:8000/...` antwortete sofort — trotzdem hing jede einzelne Playwright-Navigation zu `http://app:8000` ~15–30s mit `net::ERR_TIMED_OUT` fest (beobachtet in CI, lokal mit identischem Docker-Multi-Netzwerk-Aufbau reproduziert, siehe Kommandos unten). Isoliert per Kontrollversuche in einem echten headless-Chromium-Container:
- Direkter Zugriff über die Container-IP (`http://172.18.0.4:8000`) → sofort erfolgreich (32 ms).
- `--host-resolver-rules=MAP app 172.18.0.4` (DNS komplett umgangen, exakt dieselbe IP) → **hängt trotzdem** ~15s fest.
- Derselbe Host-Resolver-Rule-Trick mit einem gepunkteten Namen (`app.internal` statt `app`) → sofort erfolgreich (29 ms).
- Ein regulärer, gepunkteter Compose-Netzwerk-Alias (`app.e2e`, kein Chromium-Flag nötig) → sofort erfolgreich (33 ms) — das ist der eingesetzte Fix.

Das ist Chromiums **„Intranet Redirect Detection"**: für einlabelige (punktlose) Hostnamen prüft Chromium zusätzlich, ob eine zufällige Nonsens-Domain fälschlich auflöst (Wildcard-DNS-Hijacking-Erkennung) — dieser Hintergrund-Check hängt in einem Docker-Container, der nachträglich einem zweiten Bridge-Netzwerk beigetreten ist, für ~15–30s fest und blockiert dabei die eigentliche Navigation, komplett unabhängig vom tatsächlichen Netzwerk-/DNS-Zustand des Zielhosts. Ein Hostname mit Punkt umgeht die Prüfung vollständig. Fix in `docker-compose.test.yml`: `app`-Service bekommt zusätzlich zum Servicenamen einen `networks.default.aliases`-Eintrag `app.e2e`; `PLAYWRIGHT_BASE_URL` und `ALLOWED_HOSTS` zeigen auf diesen gepunkteten Alias, nicht auf den bloßen Servicenamen. Der `curl`-Retry-Loop vor den eigentlichen Tests (`.forgejo/workflows/e2e.yml`) bleibt als reine Absicherung/klares Fehlersignal bestehen, ist aber nicht mehr die eigentliche Lösung.

Lokale Reproduktion/Verifikation (ohne CI-Zugriff):
```bash
docker network create test-net
E2E_NETWORK=test-net docker compose -f docker-compose.test.yml up -d --wait   # oder ohne external, s.o.
docker run -d --name job-sim --entrypoint sh mcr.microsoft.com/playwright:v1.61.1-noble -c "sleep 600"
docker network connect liga_default job-sim   # Job-Container zusätzlich ans Compose-Netz hängen
docker exec job-sim curl -sf http://app:8000/api/config   # klappt sofort
# Playwright-Skript im Container gegen http://app:8000 navigieren lassen → hängt ~15s (ERR_TIMED_OUT)
# gegen http://app.e2e:8000 (Alias mit Punkt) → sofort erfolgreich
```

**Sackgasse — nicht wiederholen:** `networks: default: external: true` (Job-Container-Netzwerk statt eigenem Compose-Netzwerk direkt in `docker-compose.test.yml` referenzieren, um das `docker network connect` überflüssig zu machen) wurde getestet und verworfen — bei der eingesetzten Compose-Version trat ausgerechnet der `app`-Service (mit `depends_on`+`healthcheck`+`ports`, anders als `db`/`redis`) dem externen Netzwerk gar nicht erst bei (`docker network inspect` zeigte ihn nicht als Mitglied, `NetworkSettings.Networks` blieb leer) und stürzte sofort mit `could not translate host name "db" to address` ab. `db`/`redis` (ohne diese drei Optionen) traten dem externen Netzwerk dagegen anstandslos bei — wirkt wie ein Compose-Bug in der Kombination, nicht wie ein Konfigurationsfehler.

### Backup/Restore & Huey-Worker (Issue #92)

`docker-compose.yml` betreibt **dasselbe Image** in zwei Rollen: `app` (Gunicorn, via `entrypoint.sh`) und `worker` (`entrypoint: python manage.py run_huey`, überspringt `entrypoint.sh` bewusst — Migrationen/Seeding laufen nur im `app`-Service). Dazu kommt ein `redis`-Service als Huey-Broker. Grund für Huey statt Cron: kein fragiler In-Container-Daemon neben Gunicorn, sondern ein regulärer, per Docker-Restart-Policy selbstheilender Prozess — und dieselbe Infrastruktur trägt künftige asynchrone Jobs (z.B. ratenlimitierter Mail-Versand), da der `worker` dasselbe Django-Projekt (Templates, ORM, Settings) lädt wie `app`, nur mit anderem Einstiegspunkt.

- **App `backup_manager`** (`backend/backup_manager/`): Model `BackupRecord`, `registry.py` (erweiterbare Backup-Quellen, siehe `example_integration.py`), `storage.py` (`STORAGE_BACKEND=local` oder `s3`), `services.py` (`create_backup`/`restore_backup`/`rotate_backups`), Admin-UI (Erstellen/Download/Restore-aus-Storage/Upload-Restore), Commands `backup_create`/`backup_list`/`backup_restore`/`backup_rotate`.
- **DB-Dump-Methode:** Default `dumpdata`/`loaddata` (DB-agnostisch, läuft identisch gegen SQLite in Dev und Postgres in Prod, daher lokal voll testbar) statt `pg_dump` — umschaltbar über `BACKUP_DB_DUMP_METHOD=pg_dump`, braucht dann `postgresql-client` im Image (aktuell nicht enthalten).
- **Geplanter Task:** `backend/backup_manager/tasks.py`, `@db_periodic_task`, Zeitplan aus `BACKUP_CRON` (Standard-Cron-Syntax, z.B. `"0 3 * * *"`) wird in Hueys `crontab(minute=, hour=, ...)` übersetzt. Wird von `run_huey` automatisch entdeckt (`autodiscover_modules("tasks")`), keine manuelle Registrierung nötig.
- **Geteiltes Volume `backup_data`:** Muss auf `app` **und** `worker` am selben Pfad (`BACKUP_DIR`) gemountet sein — der Worker schreibt geplante Backups, die Admin-Oberfläche (läuft im `app`-Container) muss dieselben Dateien für Download/Restore lesen können. Entfällt bei `BACKUP_STORAGE_BACKEND=s3` (beide Container sprechen dann HTTP mit demselben Bucket).
- **Huey verbindet lazy:** `RedisHuey(...)`-Konstruktion löst keine Netzwerk-I/O aus — ein nicht erreichbarer Redis bricht `manage.py test`/`check`/`migrate` etc. nicht ab, erst der tatsächliche Consumer (`run_huey`) oder ein Enqueue braucht die Verbindung. Deshalb ist `huey.contrib.djhuey` gefahrlos in `INSTALLED_APPS`, auch lokal ohne laufenden Redis.
- **Neue ENV-Variablen:** siehe `.env.example` (`BACKUP_*`, `REDIS_URL`).

### Mail-Versand & Rate-Limiting

Alle **nicht-zeitkritischen** Mails (Nachrichten-Benachrichtigungen aus `nachrichten/tasks.py`, Vereins-Einladungsmail aus `vereinsverwaltung/api.py:einladen`) laufen über `backend/mail_utils.py:send_mail_rate_limited()` statt direkt über Djangos `send_mail()`. Diese Funktion enqueued einen Huey-Task (`send_mail_task`), der vor dem Versand `HUEY.rate_limit('mail', MAIL_RATE_LIMIT, MAIL_RATE_LIMIT_WINDOW_SECONDS).acquire()` aufruft — Hueys eingebauter Rate-Limiter (`huey.api.Huey.rate_limit`, Storage-Counter-basiert, funktioniert korrekt über mehrere Worker hinweg). Wird das Kontingent im aktuellen Zeitfenster überschritten, wirft `.acquire()` intern `RateLimitExceeded`; Hueys Executor fängt das automatisch ab und plant den Task verzögert neu ein (`huey.api.Huey._execute`) — die Mail geht nicht verloren, sondern wird nur später gesendet. Grund: Viele E-Mail-Provider begrenzen die Versandrate pro Minute/Stunde und werten ein Überschreiten als Spam-Indiz.

`MAIL_RATE_LIMIT` (Anzahl) und `MAIL_RATE_LIMIT_WINDOW_SECONDS` (Fenster in Sekunden) sind ENV-gesteuert, Default deaktiviert (`MAIL_RATE_LIMIT=0`).

**MFA-Login-/Resend-Codes sind bewusst ausgenommen** (`accounts/api.py:_send_mail_otp`, weiterhin direktes `send_mail()`) — sie sind zeitkritisch im Anmeldevorgang, eine Verzögerung durch Rate-Limiting oder Huey-Queueing würde den Login blockieren. Bei einer neuen Mail-Versand-Stelle immer entscheiden: zeitkritisch (Login-Flow, Nutzer wartet aktiv) → direktes `send_mail()`; alles andere → `send_mail_rate_limited()`.

**Tests:** `HUEY` ist ein Prozess-weites Singleton — der Rate-Limit-Zähler bleibt zwischen Testfällen erhalten, sofern nicht explizit zurückgesetzt (`HUEY.rate_limit(name, limit, per).reset()` in `setUp()`/`tearDown()`). `_MAIL_RATE_LIMIT`/`_MAIL_RATE_LIMIT_WINDOW_SECONDS` werden einmalig beim Modul-Import aus der Umgebung gelesen — in Tests über `unittest.mock.patch('backend.mail_utils._MAIL_RATE_LIMIT', ...)` überschreiben, nicht über `override_settings` (kein Django-Setting).

## Environment

Copy `.env.example` to `.env` in the repo root. Key variables:
- `SECRET_KEY` — Django secret key (**Pflicht** — fehlt er, startet Django nicht)
- `DEBUG` — `True` in dev, `False` in prod (Default: `False`)
- `ALLOW_REGISTRATION` — set to `False` to disable public sign-up
- `CORS_ALLOWED_ORIGINS` — add frontend origin in production
- `CACHE_BACKEND` / `CACHE_LOCATION` — optional; Default: `LocMemCache`. In Prod mit mehreren Gunicorn-Workern Redis/Memcached empfohlen (Rate-Limiter zählt sonst pro Prozess)
- `REDIS_URL` / `BACKUP_*` — Huey-Broker + Backup/Restore-Konfiguration, siehe „Backup/Restore & Huey-Worker" weiter oben
- `MAIL_RATE_LIMIT` / `MAIL_RATE_LIMIT_WINDOW_SECONDS` — Mail-Ratenbegrenzung für nicht-zeitkritische Mails, siehe „Mail-Versand & Rate-Limiting" weiter oben

In Docker the frontend API URL is hardcoded to `/api` (same origin); the Vite dev server proxies `/api` → `http://localhost:8000` locally so no env var is needed in dev either.

**Vite dev proxy** (`frontend/vite.config.ts`): Proxies both `/api` and `/media` to `http://localhost:8000`. The `/media` proxy is essential for uploaded logo images (Django `MEDIA_URL=/media/`) to load in development.

## RBAC / Berechtigungen

Django's eingebautes Groups-&-Permissions-System wird genutzt. Gruppen und Rechte werden über `/api/auth/me` ans Frontend geliefert.

### Rollen-Seeding
- Standard-Rollen werden per `python manage.py seed_roles` angelegt (idempotent, läuft im Docker-Entrypoint automatisch).
- Rollendefinition: `backend/accounts/management/commands/seed_roles.py`
- **Wenn neue Modelle/Permissions hinzukommen → immer die betroffenen Rollen in `seed_roles.py` aktualisieren.**
- Rollen: Sportleiter, Ligaleiter, Ausrichter, Admin — Details in `FACHLICHKEIT.md`

### Grundprinzip: Zugriffskontrolle immer über Permissions, nie über Gruppen-Namen

RBAC bedeutet hier explizit **Permission-based**, nicht **Group-based** Access Control — Endpoints und Frontend-UI fragen immer eine Permission ab, nie einen Gruppennamen. Das entkoppelt UI-/Endpoint-Logik von der konkreten Rollenzuordnung und erlaubt gruppenunabhängige Sichtbarkeit.

**Bei neuen Modellen/Features mit Rollen-Bezug:**
1. Django-Standard-Permissions (`view_`/`add_`/`change_`/`delete_<model>`) nutzen, die für jedes Model automatisch entstehen — oder bei Bedarf eine zusätzliche Custom-Permission in `Meta.permissions` definieren (nur wenn kein Standard-CRUD-Verb passt, z.B. `run_wettkampftag`).
2. Endpoints prüfen diese Permission direkt (`_can(user, 'app.codename')`), **nicht** `is_ligaleiter()`/`is_ausrichter()`/`is_sportleiter()` — diese Helper sind ausschließlich für **Backend-internes Region-/Vereins-Scoping** reserviert (BFS über Regionen, Verein-Zuordnung ermitteln), nicht für die Zugriffsentscheidung "darf dieser User das überhaupt?".
3. Die neue(n) Permission(s) in `seed_roles.py` den passenden Gruppen zuweisen (`ROLES`-Dict erweitern) — das ist der einzige Ort, an dem die Rolle→Permission-Zuordnung gepflegt wird.
4. Frontend prüft ausschließlich `auth.hasPermission('app.codename')`, nie `auth.hasGroup(...)`.

Beispiel (Issue #74, `DruckVorlage`): Statt `is_ligaleiter(user)` im Controller abzufragen, werden `wettkampf.view_druckvorlage`/`add_`/`change_`/`delete_druckvorlage` genutzt und in `seed_roles.py` an `Ligaleiter` (alle vier) sowie `Ausrichter` (nur `view_`) vergeben.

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
ligaleiter_region_ids(user)  # set[int] — BFS über verwaltete_ligen
sportleiter_verein_ids(user) # set[int] — user.zugeordnete_vereine
ausrichter_verein_ids(user)  # set[int] — user.zugeordnete_vereine
```

Die Zuordnung läuft immer über `Verein.mitarbeiter` (ManyToMany `zugeordnete_vereine`), nicht über `vereinsmitglied.verein`.

### Ligaleiter-Filter-Muster
`Veranstaltung.ligaleiter` (FK) und `Liga.verantwortlicher` (FK) sind **zwei verschiedene Felder**. Für die Frage „Welche Veranstaltungen/Wettkampftage gehören zu einem Ligaleiter?" immer `verwaltete_ligen` nutzen, nie `veranstaltung.ligaleiter`:

```python
# FALSCH — filtert auf das explizit gesetzte Formularfeld:
qs = qs.filter(ligaleiter=request.user)

# RICHTIG — filtert auf die tatsächliche organisatorische Zuständigkeit:
if is_ligaleiter(request.user):
    liga_ids = list(request.user.verwaltete_ligen.values_list('id', flat=True))
    qs = qs.filter(liga_id__in=liga_ids)  # oder veranstaltung__liga_id__in=...
```

`is_ligaleiter()` und `ligaleiter_region_ids()` kommen aus `vereinsverwaltung/utils.py`.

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

**nachrichten** (Issue #96, #98–#104 — Berechtigungsmatrix in FACHLICHKEIT.md):
- `GET /api/nachrichten` — eigener Posteingang (gesendet + empfangen)
- `GET /api/nachrichten/{id}` — Detail inkl. komplettem Thread (Wurzel + alle Antworten, rekursiv); 403 falls weder sender noch empfaenger noch is_staff
- `POST /api/nachrichten` — neue Nachricht/Antwort; `empfaenger_id: int | 'admins'` (Sonderwert für Fan-out an alle is_staff-User)
- `POST /api/nachrichten/broadcast` — Ligaleiter-Broadcast an alle Sportleiter einer Veranstaltung; **muss vor `/{id}` deklariert sein** (siehe Routing-Falle oben)
- `PATCH /api/nachrichten/{id}/gelesen` — als gelesen markieren, nur eigener Empfänger
- `GET /api/nachrichten/empfaenger-optionen` — rollenabhängige Empfänger-Liste (kein Client-Hardcoding)
- `GET /api/nachrichten/ungelesen-anzahl` — Zähler für Navbar-Badge
- `GET /api/auth/me` / `PATCH /api/auth/profile` — liefern/setzen zusätzlich `benachrichtigungsintervall` (Default `TAEGLICH`, siehe „Mail-Versand & Rate-Limiting")

### Frontend-Seiten (öffentlich, kein Login)
- `/ligen` — Kaskadierender Card-Picker durch die Liga-Hierarchie; Suche über Name + Region
- `/ligen/[liga_id]` — Liga-Hub: Tabs für Überblick, Tabelle, Ergebnisse, Statistiken
- `/ligen/[liga_id]/match/[match_id]` — Match-Detailseite: Pfeilwerte beider Teams je Satz + Schnitt
- `/vereine` — Wizard: Region-Auswahl → Vereinsliste; Freitext-Suche zeigt Regionen + Vereine
- `/vereine/[id]` — Vereins-Detailseite (Schützen-Schnitt-Tabelle, Tabellenverlauf)
- `/einladung/[token]` — Registrierung via Einladungs-Token; lädt Vereinsname + Rolle, nimmt Username + Passwort an; funktioniert auch wenn `ALLOW_REGISTRATION=False`

### Frontend-Seiten (Login erforderlich)
- `/profile` — E-Mail + Passwort ändern, Gruppen anzeigen, Benachrichtigungsintervall (Mail-Frequenz für Nachrichten) einstellen
- `/nachrichten` — Posteingang (gesendet + empfangen), rollenunabhängig für alle eingeloggten Nutzer, kein `PermGuard`
- `/nachrichten/[id]` — Thread-Ansicht + Antworten
- `/nachrichten/neu` — neue Nachricht; Ligaleiter zusätzlich Broadcast an alle Sportleiter einer Veranstaltung
- `/verwaltung` — Übersichtsseite mit Kacheln für alle Verwaltungsbereiche (Stammdaten)
  - `/verwaltung/benutzer` — Benutzerverwaltung (Tabelle + Edit-Modal), Gruppenübersicht
  - `/verwaltung/vereine` — Vereinsübersicht und Formular (`/verwaltung/vereine/[id]`, `/verwaltung/vereine/neu`)
  - `/verwaltung/mitglieder` — Vereinsmitglieder-Übersicht und Formular (`/verwaltung/mitglieder/[id]`, `/verwaltung/mitglieder/neu`)
  - `/verwaltung/ligen` — Liga-Übersicht und Formular (`/verwaltung/ligen/[id]`, `/verwaltung/ligen/neu`); inkl. Logo-Upload
  - `/verwaltung/regionen` — Logo-Verwaltung für Regionen (Staff + Ligaleiter)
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
    obj.geburtsdatum = date(1900, 1, 1)
    obj.user = None
    # ... weitere Felder
    obj.save()
    return 200, {'status': 'anonymisiert', 'message': '...'}
```

**Ausnahme `Vereinsmitglied`:** Dieses generische Muster ist eine Vorlage für neue Modelle — bei `Vereinsmitglied` (Schützen) werden `vorname`/`nachname` bewusst **nicht** überschrieben, da sie für die Nachvollziehbarkeit historischer Ergebnislisten benötigt werden. Fachliche Begründung siehe [FACHLICHKEIT.md](FACHLICHKEIT.md) („DSGVO-Löschregel").

Django Ninja unterstützt mehrere Response-Codes: `response={204: None, 200: MeinSchema}`. Frontend muss beide Fälle behandeln (204 = gelöscht, 200 + status = anonymisiert).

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

**`/security-check`** ruft den Security-Reviewer-Subagenten auf — in Claude Code den custom Subagenten `security-reviewer` (`.claude/agents/security-reviewer.md`), in OpenCode den Built-in-Subagenten-Typ `security`. Dieser prüft **nicht nur den letzten Commit**, sondern alle Änderungen seit dem letzten Review: Diff-Bereich = lokaler Git-Tag `security-reviewed..HEAD` (Fallback bei fehlendem Tag: Merge-Base zu `main`) plus uncommitted Changes. Nach dem Review setzt der Subagent den Tag per `git tag -f security-reviewed HEAD` neu — rein lokal, wird nicht gepusht. Fehlt der Tag (z.B. nach frischem Checkout), umfasst der erste Review entsprechend mehr Commits.

## Working with Claude Code & OpenCode

- **Diese Datei wird von beiden Tools gelesen:** `CLAUDE.md` ist die kanonische Quelle, `AGENTS.md` ein Symlink darauf (siehe Kopf dieser Datei). Nie beide Dateien getrennt pflegen — es gibt nur eine physische Datei.
- Whenever a conversation surfaces information useful for this file (stack decisions, conventions, workflow details, architecture clarifications), update `CLAUDE.md` immediately without waiting to be asked.
- **Fachliche Informationen** (Domänenregeln, Berechnungslogik, Exportformate, Prozessbeschreibungen) gehören in **[FACHLICHKEIT.md](FACHLICHKEIT.md)** — dort automatisch ergänzen, sobald sie im Chat auftauchen.
- **Planung vor Umsetzung:** Vor jeder Implementierung zuerst kurz und knapp erklären, wie die Umsetzung geplant ist. Erst nach ausdrücklicher Genehmigung beginnen.
- **Security-Review nach jeder Umsetzung:** Nach dem Implementieren eines Features den @security Subagenten aufrufen oder `/security-check` ausführen — frage nach, ob das Feature umgesetzt ist und jetzt die Security Analyse stattfinden soll.

## Teststrategie & Umgang mit Tests

Bestehende Test-Dateien (Backend **und** Frontend) sind **schreibgeschützt** und dürfen nicht eigenständig verändert werden.

- **Bricht eine Systemänderung einen bestehenden Test**, muss das zuerst mit dem User erörtert und eine Genehmigung eingeholt werden — bevor der Test angefasst wird.
- **Niemals um einen Test herumarbeiten**, um ihn grün zu halten (z.B. Rückgabeformat still anpassen, Funktion umbenennen ohne inhaltliche Notwendigkeit). Ein brechender Test ist ein Signal, kein Hindernis.
- **Neue Tests für neue Features** sind erwünscht und dürfen ohne Rückfrage erstellt werden.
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

### Icon-only Buttons / Tooltips

Jeder Button ohne sichtbaren Text-Label (nur ein `<Icon>`) **muss** ein Tooltip bekommen — über die Sveltestrap `Tooltip`-Komponente (`@sveltestrap/sveltestrap`), **nicht** über das native `title`-Attribut:

```svelte
<Button id="delete-liga-{row.id}" color="outline-danger" size="sm" onclick={...}>
  <Icon name="trash" />
</Button>
<Tooltip target="delete-liga-{row.id}" delay={500}>{$_('ligen.confirm_delete_title')}</Tooltip>
```

- `delay={500}` (Zahl in Millisekunden) — die Komponente kennt nur einen einzigen Show-Delay, Hide ist immer sofort
- `target` referenziert die `id` des Buttons als String (ohne `#`)
- Bei `{#each}`-Schleifen: `id` pro Zeile eindeutig machen (z.B. `id={"delete-liga-" + row.id}`)
- Tooltip-Text kommt aus i18n, als Slot-Kind der `Tooltip`-Komponente

## Code conventions

- Frontend uses **Svelte 5 runes** (`$state`, `$derived`, `$effect`) — do not use legacy stores or `writable()`
- Svelte files are forced into runes mode globally via `svelte.config.js`
- Prettier: tabs, single quotes, 100-char line width (configured in `frontend/.prettierrc`)
- German locale and `Europe/Berlin` timezone are set in Django settings