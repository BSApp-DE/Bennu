# TICKET-20260527-952: Ligabeschreibung unter Wettkampftage

**Datum:** 2026-05-27
**Typ:** Refactoring
**Priorität:** Normal
**Status:** Done

## Beschreibung
unter Ligaübersicht/Liga/Überblick sollte die Beschreibung der Liga unter die aktuellen Wettkampftage.

## Akzeptanzkriterien
Zuerst erscheint die Wettkampftage darunter dann die beschreibung

---
## Claude's Notizen / Ausführung

**Änderung:** Reine Umstrukturierung innerhalb des `uebersicht`-Tab-Blocks in `frontend/src/routes/ligen/[liga_id]/+page.svelte`.

- Beschreibungs-Card aus der Position **vor** dem Wettkampftage-Block herausgelöst
- An die Position **nach** dem Wettkampftage-Block (bzw. dem "keine Saison"-Fallback) eingefügt
- Kein funktionaler Code verändert, nur die Render-Reihenfolge
