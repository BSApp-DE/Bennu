# TICKET-20260531-534: BUG-Ligaleiter-Veriene bearbeiten

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Ligaleiter möchte ich vereine bearbeiten können. Aktuell kann ich auf den stift drücken aber es passiert nichts

## Akzeptanzkriterien
Ich kann bei Vereinen die in meiner Region oder den Regionen darunter ansässig sind die Details bearbeiten

---
## Claude's Notizen / Ausführung
seed_roles.py: Ligaleiter erhält `change_verein`. Backend `update_verein()` prüft jetzt via `is_ligaleiter` + `ligaleiter_region_ids`, ob der Verein in der eigenen Region liegt — sonst 403.
