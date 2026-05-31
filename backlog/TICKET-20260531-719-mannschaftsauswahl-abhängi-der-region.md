# TICKET-20260531-719: Mannschaftsauswahl abhängi der Region

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte beim Melden der Mannschaften nur diese bekommen, die auch abhängig der  Region der Liga möglich sind. 

## Akzeptanzkriterien
Wenn ich in einer Veranstaltung aus dem Pool Mannschaften holen möchte, werden mir nur die Mannschaften angezeigt, welche in Vereinen in der Region der Liga oder der darunter liegenden Region sind.

---
## Claude's Notizen / Ausführung
Backend: `list_mannschaften` filtert bei `pool=True` + `veranstaltung_id` die Mannschaften auf Vereine im Regionsbaum der Liga (neue `_region_subtree(root_id)`-Hilfsfunktion per BFS). Frontend: Pool-Call übergibt jetzt `veranstaltung_id` mit.
