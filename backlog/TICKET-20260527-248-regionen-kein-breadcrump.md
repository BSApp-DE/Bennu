# TICKET-20260527-248: Regionen kein Breadcrump

**Datum:** 2026-05-27
**Typ:** Bugfix
**Priorität:** Normal
**Status:** Done

## Beschreibung
Verwaltung/Regionen keine Breadcrumb navigation wie bei den andern Menüpunkten

## Akzeptanzkriterien
Zurück button entfernt und dafür Breadcrump eingefügt

---
## Claude's Notizen / Ausführung

**Analyse:**
Die Seite `/verwaltung/regionen/+page.svelte` hatte einen „Zurück"-Button (`<Button color="secondary">`) anstelle der Standard-Breadcrumb-Navigation, die alle anderen Verwaltungsseiten verwenden (z. B. `/verwaltung/vereine`).

**Lösung:**
- `Breadcrumb`-Komponente (`src/lib/components/Breadcrumb.svelte`) importiert
- Zurück-Button und das umgebende `d-flex`-Wrapper-Div entfernt
- Breadcrumb mit zwei Einträgen eingefügt: `Verwaltung → /verwaltung` + `Regionen` (kein href = aktuelle Seite)
- Überschrift und Untertitel in eigenem `div.mb-4` belassen

**Geänderte Datei:** `frontend/src/routes/verwaltung/regionen/+page.svelte`
