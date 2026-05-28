# TICKET-20260528-561: Neue Fehler und Succes Benachrichtigungen

**Datum:** 2026-05-28
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte ein "globales" System im Frontend welches unten rechts Meldungen für 10 Sekunden anzeigt. Es geht hier um Statusmeldungen wie Mannschaft erfolgreich angelegt oder Fehler bei der Eingabe. Weiterhin möchte ich für den Benutzer klar verständliche Fehlermeldungen bei HTTP 4xx Fehler, sodass z.B. für den User ersichtlich ist, dass es die Mitgliedsnummer bereits gibt etc.

## Akzeptanzkriterien
Ich bekomme klar lesbare Fehler und Erfolgsmeldungen, welche für 15 Sekunden oder bis zum wegklicken sichtbar ist.

---
## Claude's Notizen / Ausführung

### Architektur

Ein globaler Toast-Store als Svelte-5-Singleton (kein `$state` in einer Klasse, sondern modul-level `$state`) stellt sicher, dass alle Seiten und Komponenten denselben Store teilen.

### Neue Dateien

**`src/lib/stores/toast.svelte.ts`** — Toast-Store (Singleton):
- Typen: `success | danger | warning | info`
- `toasts.success(msg)` / `.error(msg)` / `.warning(msg)` / `.add(type, msg, durationMs)`
- `toasts.dismiss(id)` — manuelles Wegklicken
- Auto-Dismiss nach 15 Sekunden (konfigurierbar)
- `toastFromError(e: unknown)` — extrahiert `detail` aus `APIError.data`; bei 4xx-Fehlern ohne `detail` wird eine verständliche Standardmeldung auf Deutsch angezeigt (400, 401, 403, 404, 409, 422, 429, 500)

**`src/lib/components/ToastContainer.svelte`** — Darstellung:
- `position: fixed; bottom: 0; right: 0` (Bootstrap `position-fixed bottom-0 end-0`)
- Bootstrap-Toast-Markup mit `text-bg-{type}` für farbige Hintergründe
- Passendes Bootstrap-Icon je Typ (check-circle, exclamation-triangle, …)
- Schließen-Button ruft `toasts.dismiss(id)` auf

### Geänderte Dateien

**`src/routes/+layout.svelte`**:
- `import ToastContainer` hinzugefügt
- `<ToastContainer />` nach `<main>` eingefügt → global auf allen Seiten sichtbar

**`src/lib/components/NachmeldungModal.svelte`**:
- Inline-`error`-State und Alert entfernt
- Alle Fehler/Erfolgs-Rückmeldungen über `toastFromError(e)` bzw. `toasts.success(…)` / `toasts.error(…)`

### Nutzung in neuen Komponenten / Seiten

```ts
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

// Erfolg
toasts.success('Mannschaft erfolgreich angelegt.');

// Fehler aus API-Call
try {
  await api.doSomething();
} catch (e) {
  toastFromError(e); // zeigt detail-Meldung oder Fallback
}
```
