# TICKET-20260531-553: BUG-Bei 2. Mannschaft aus gleichem Verein

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Wenn ich eine zweite Mannschaft vom gleichen verein in die Veranstaltung einschreiben möchte bekomme ich eine Fehlermeldung. Dies sollte aber möglich sein

## Akzeptanzkriterien
Ich bekomme eine Warnund, dass dieser Verein bereits vertreten ist aber es wird die 2. Mannschaft in die Veranstaltung geholt.

---
## Claude's Notizen / Ausführung
Backend: Unique-Constraint `unique_mannschaft_verein_veranstaltung` aus Mannschaft-Model entfernt (Migration 0012) und Application-Level-Check in `assign_mannschaft` gelöscht. Frontend: `assignFromPool()` prüft vor dem Assign ob der Verein bereits gemeldet ist und zeigt eine gelbe Warnung — Assignment wird aber trotzdem durchgeführt. Test `test_assign_verein_twice_rejected` → `test_assign_verein_twice_allowed` (mit Genehmigung).
