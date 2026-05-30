# TICKET-20260530-399: LIGALEITER-Vereinsmitglieder erstellen

**Datum:** 2026-05-30
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich muss als Ligaleiter in den Vereinen in meiner Region und der darunter liegenden Regionen Vereinsmitglieder erstellen können.

## Akzeptanzkriterien
Ich kann in den Vereinen die in meiner Verwaltung sind Vereinsmitglieder erstellen

---
## Claude's Notizen / Ausführung
seed_roles.py: Ligaleiter erhält `add/change/delete_vereinsmitglied`. Backend `create_mitglied()` prüft jetzt via `ligaleiter_region_ids`, ob der Ziel-Verein in seiner Region liegt — sonst 403.
