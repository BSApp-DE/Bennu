# TICKET-20260602-283: Region bei Verein filtern auf zuständigkeit

**Datum:** 2026-06-02
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Bei den Vereinen darf der Dropdown der Regionen nur diese beinhalten, für die der entsprechende Benutzer Berechtigungen hat. Bei Sportleiter ist dies die Region in der sein Verein aktuell ist. Bei Ligaleiter ist es die Region in der seine höchte Liga ist und alle Regionen darunter

## Akzeptanzkriterien
ich sehe als Sportleiter nur die Region in der mein Verein gerade ist. Als Ligaleiter sehe ich nur die Regionen die zu meinen Ligen gehören.

---
## Claude's Notizen / Ausführung
- In `RegionController.list_regionen()` (backend/vereinsverwaltung/api.py) `elif is_sportleiter`-Branch ergänzt:
  Sportleiter sieht nur Regionen der Vereine, denen er als Mitarbeiter zugeordnet ist.
- Staff sieht alle, Ligaleiter sieht BFS-Baum seiner Ligen, Sportleiter sieht nur eigene Vereinsregionen.
