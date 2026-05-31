# TICKET-20260531-732: Rückennummer mit Logo der Liga

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte auf der Rückennummer zwischendem Namen der Liga und dem Namen des Schützen das Logo der Liga haben.

## Akzeptanzkriterien
Auf der Rückennummer sehe ich das Logo der Liga an der passenden stellen.

---
## Claude's Notizen / Ausführung
`_load_wtag_context` ergänzt um `liga_logo_b64` (Liga-Logo als base64 data-URI via `_logo_base64()`). Template `rueckennummern.html`: `<img class='liga-logo'>` zwischen Liga-Name-Header und Schützenname eingefügt. Wenn kein Logo vorhanden, bleibt der img-Tag weg ({% if %}-Guard).
