# TICKET-20260530-459: LIGALEITER-Mannschaften erstellen

**Datum:** 2026-05-30
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Ligaleiter muss ich in meiner Region und den darunter liegenden Regionen Mannschaften erstellen können

## Akzeptanzkriterien
ICh kann als Ligaleiter in meiner Region und der darunterliegenden Regionen Mannschaften erstellen

---
## Claude's Notizen / Ausführung
seed_roles.py: Ligaleiter erhält `add_mannschaft` und `delete_mannschaft`. Backend `create_mannschaft()` und `delete_mannschaft()` prüfen jetzt via `ligaleiter_region_ids`, ob der Verein der Mannschaft in seiner Region liegt — sonst 403.
