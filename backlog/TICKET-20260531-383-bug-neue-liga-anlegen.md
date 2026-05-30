# TICKET-20260531-383: BUG-Neue Liga anlegen

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
wenn ich als Ligaleiter eine neue Liga anlege, wird kein Verantwortlicher eingetragen

## Akzeptanzkriterien
Ich werde automatisch als Verantwortlicher eingetragen.

---
## Claude's Notizen / Ausführung
Frontend `ligen/[id]/+page.svelte`: Im `else`-Zweig (isNew) wird nach dem Laden der Referenzdaten `verantwortlicherId = auth.user?.id` gesetzt. Damit ist der Ligaleiter beim Anlegen einer neuen Liga direkt als Verantwortlicher vorausgewählt.
