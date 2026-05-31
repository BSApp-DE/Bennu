# TICKET-20260531-029: SPORTLEITER-Fehler beim hochladen eines Vereinslogos

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Sportleiter bekomme ich einen Fehler, wenn ich ein Logo in der Vereinsdetails hochladen möchte.

## Akzeptanzkriterien
ich kann Vereinslogos hochladen

---
## Claude's Notizen / Ausführung
`_check_logo_permission()` in `vereinsverwaltung/api.py` nutzte `request.user.vereinsmitglied.verein_id` — ein Sportleiter hat aber kein zwingend hinterlegtes `vereinsmitglied`. Fix: Ligaleiter-Pfad via `ligaleiter_region_ids`, Sportleiter-Pfad via `request.user.zugeordnete_vereine.filter(pk=verein_id).exists()`.
