# TICKET-20260527-899: Schusszettel Navigation

**Datum:** 2026-05-27
**Typ:** Feature
**Priorität:** Hoch
**Status:** Done

## Beschreibung
Ich hätte gerne eine Navigation, bei der ich zwischen den Schusszetteln navigieren kann (Nächster und vorheriger) sodass ich einfach einen nach dem andern eingeben kann.

## Akzeptanzkriterien
Es gibt zwei neue Buttons, mit denen ich zum nächten und vorherigen Schusszettel switchen kann. Bei ungespeicherten eingaben muss eine Warnung ausgegeben werden

---
## Claude's Notizen / Ausführung

**Ansatz:** Navigation innerhalb derselben `+page.svelte`-Route via `goto()` + reaktivem `matchId`-Derived.

**Geänderte Datei:** `frontend/src/routes/durchfuehrung/[tag_id]/schusszettel/[match_id]/+page.svelte`

**Umsetzung:**

1. **Spielplan laden:** In `loadData()` wird parallel zum Schusszettel auch der Spielplan des Wettkampftags (`getSpielplan(tagId)`) geladen und in `spielplan` gespeichert.

2. **Sortierte Navigation:** `sortedBegegnungen` (Derived) sortiert den Spielplan nach Bahnnummer → liefert die korrekte Reihenfolge. `currentNavIndex`, `prevMatchId` und `nextMatchId` werden daraus abgeleitet.

3. **Positionsanzeige:** Badge in der Seitenüberschrift zeigt `"X / Y"` (aktuelle Position / Gesamtzahl).

4. **Vorwärts/Zurück-Buttons:** Zwei Buttons (`‹ Vorheriger` / `Nächster ›`) in der Aktionsleiste beider Phasen (Auswahl + Eingabe). Sind an `prevMatchId`/`nextMatchId` gebunden — `disabled` wenn kein Vorgänger/Nachfolger existiert.

5. **Dirty-Guard:** `isDirty`-State-Variable wird bei jeder Wertänderung (`enterValue`, `deleteValue`) auf `true` gesetzt und nach erfolgreichem Speichern auf `false`. `navigateToMatch()` fragt per `window.confirm()` nach Bestätigung, wenn noch ungespeicherte Daten vorhanden sind.

6. **Reaktive Navigation:** `$effect` trackt `matchId` synchron → Svelte re-triggert `loadData()` beim `goto()`-Aufruf auf die neue Match-ID automatisch.

**Neue i18n-Keys:** `schusszettel.nav_prev`, `nav_next`, `nav_position`, `nav_unsaved_warning` (DE + EN).
