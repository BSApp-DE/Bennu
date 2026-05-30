# TICKET-20260531-172: LIGALEITER-Durchführung

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Ligaleiter will ich für meine Veranstaltungen die Wettkampfdruchführung machen können

## Akzeptanzkriterien
Ich kann die Wettkampftage druchführen.

---
## Claude's Notizen / Ausführung
seed_roles.py: Ligaleiter erhält nun `view/add/change/delete_mannschaftsmitglied` — ohne diese schlugen Startaufstellung und Nachmeldungen in der Durchführung fehl. Kein Frontend-Eingriff nötig; der bestehende Permission-Check `change_wettkampftag` reichte bereits für den Seitenzugriff.
