# TICKET-20260529-769: Tabellenanzeige für Beamer

**Datum:** 2026-05-29
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte die Möglichkeit haben, eine spezielle Seite aufrufen zu können in der die aktuelle Tabelle angezeigt wird. Diese soll ich jede Sekunde aktualisieren. Die siete soll in einem zweiten Browserfenster auf einem Beamer angezeigt werden. Es soll die aktuelle Zeit angezeigt werden und der Name der Liga.

## Akzeptanzkriterien
Ich habe die Möglichkeit über einen Button in der Durchführung einen neuen Tab zu öffnen in dem der Name der Liga, die aktuelle Zeit sowie die aktuelle Tabelle angezeigt wird. Dies soll sich sekündlich aktualisieren, sodass auch neue Eingaben direkt angezeigt werden.

---
## Claude's Notizen / Ausführung

### Implementierung

**Neue Seite:** `frontend/src/routes/beamer/[veranstaltung_id]/+page.svelte`

- Ruft `publicApi.getTabelle(veranstaltungId)` auf (öffentlicher Endpunkt, kein Login erforderlich — Seite kann in separatem Browser-Fenster ohne Auth geöffnet werden)
- Liga-Name wird via URL-Query-Parameter `?liga=...` übergeben (vermeidet zusätzlichen API-Call)
- `onMount`: startet zwei `setInterval`-Timer — Uhr (1 s) und Tabellen-Refresh (1 s)
- `onDestroy`: räumt beide Intervalle auf
- Dark-Theme (`#0d1117`), große Schrift (1,7 rem Tabelle, 2,4 rem Liga-Name, 2,8 rem Uhr)
- Top-3-Plätze erhalten Gold-/Silber-/Bronze-Medaillen-Icons
- Satzpunkte-Differenz farbig: grün (positiv) / rot (negativ)

**Button in Durchführung:** `frontend/src/routes/durchfuehrung/[tag_id]/+page.svelte`

- Button „Beamer-Ansicht" öffnet `/beamer/{veranstaltung.id}?liga={liga_name}` in neuem Tab (`window.open(..., '_blank')`)
- Nur sichtbar wenn `veranstaltung` geladen ist
- TypeScript-Problem (Narrowing in Closures) gelöst mit `{@const va = veranstaltung}` Pattern

**i18n:** Neue Keys in `de.json` und `en.json` unter `durchfuehrung.beamer_btn` und gesamtem `beamer`-Namespace (title, loading, empty, pos, mannschaft, mp, sp).
