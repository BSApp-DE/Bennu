# TICKET-20260528-280: Frontend Testing

**Datum:** 2026-05-28
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Alle Seiten und Componenten müssen über ein CI/CD Fähiges Testng modul gestestet werden

## Akzeptanzkriterien
Es gibt ein passendes Testing modul und für jede Componente und Seite die passenden Tests

---
## Claude's Notizen / Ausführung

### Entscheidungen

**Testing-Stack:**
- **Vitest** als Test-Runner (Vite-nativ, sehr schnell)
- **@testing-library/svelte v5** für Komponenten-Rendering (unterstützt Svelte 5 Runes)
- **happy-dom** als Browser-Umgebung (schneller als jsdom)
- **@testing-library/user-event** für User-Interaktionen
- **@vitest/coverage-v8** für Code-Coverage-Reports

**Wichtige Konfigurationsentscheidung:**

Separate `vitest.config.ts` statt Tests in `vite.config.ts`, weil:
1. `sveltekit()` kompiliert Svelte-Komponenten für SSR (Server), `mount()` schlägt fehl
2. Für Tests wird `svelte()` direkt verwendet (Browser-Mode)
3. `resolve.conditions: ['browser']` zwingt Svelte 5 zur Verwendung von `index-client.js`
4. Statische Mock-Dateien für `$app/*` (navigation, environment, stores) via Alias

### Implementierung

**Neue Dateien:**
- `vitest.config.ts` — Test-Konfiguration mit Browser-Conditions und `$app/*`-Aliases
- `src/tests/setup.ts` — Globales Setup: jest-dom Matchers + svelte-i18n Initialisierung
- `src/tests/mocks/navigation.ts` — Mock für `$app/navigation`
- `src/tests/mocks/environment.ts` — Mock für `$app/environment`
- `src/tests/mocks/stores.ts` — Mock für `$app/stores`

**Test-Dateien (117 Tests in 20 Test-Suites):**

*Komponenten:*
- `src/tests/components/Breadcrumb.test.ts` — 5 Tests
- `src/tests/components/AuthCard.test.ts` — 3 Tests (mit Wrapper-Komponente)
- `src/tests/components/FormField.test.ts` — 10 Tests
- `src/tests/components/PermGuard.test.ts` — 6 Tests (Auth-Mock via vi.hoisted)
- `src/tests/components/DataTable.test.ts` — 12 Tests (Filter, Sort, Pagination)
- `src/tests/components/ConfirmModal.test.ts` — 6 Tests
- `src/tests/components/ToastContainer.test.ts` ��� 5 Tests

*API:*
- `src/tests/api/client.test.ts` — 10 Tests (APIError, GET/POST/PATCH/DELETE)

*Stores:*
- `src/tests/stores/auth.test.ts` — 11 Tests (login, logout, permissions, groups)
- `src/tests/stores/toast.test.ts` — 13 Tests (add, dismiss, auto-dismiss, toastFromError)

*Routen:*
- `src/tests/routes/home.test.ts` — 4 Tests
- `src/tests/routes/login.test.ts` — 4 Tests
- `src/tests/routes/register.test.ts` — 4 Tests
- `src/tests/routes/profile.test.ts` — 6 Tests
- `src/tests/routes/ligen.test.ts` — 5 Tests
- `src/tests/routes/liga-detail.test.ts` — 3 Tests
- `src/tests/routes/vereine.test.ts` — 4 Tests
- `src/tests/routes/tabelle.test.ts` — 2 Tests
- `src/tests/routes/verwaltung.test.ts` — 4 Tests
- `src/tests/routes/durchfuehrung.test.ts` — 3 Tests

**NPM-Skripte:**
```bash
npm test              # einmalig (CI/CD)
npm run test:watch    # im Watch-Mode (Entwicklung)
npm run test:coverage # mit Coverage-Report
```

### Technische Besonderheiten

- `vi.hoisted()` für Mock-Objekte in `vi.mock()` Factories (Hoist-Problem vermeiden)
- Wrapper-Svelte-Komponenten für Snippet-basierte Komponenten (AuthCard, PermGuard)
- i18n-Strings werden synchron via `init()` geladen — Tests prüfen echte DE-Strings
- Die Warnung `state_referenced_locally` in DataTable.svelte ist bekannt (kein Bug, nur eine Svelte-Warnung)

### CI/CD Integration

Die Tests laufen komplett ohne Backend und ohne Browser-Aufruf. Empfohlener GitHub Actions Schritt:
```yaml
- name: Frontend Tests
  working-directory: frontend
  run: npm test
```
