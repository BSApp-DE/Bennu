# TICKET-20260531-404: SPORTLEITER-Vereinsmitglieder nur die eigenen

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Sportleiter sehe ich nur die Vereinsmitglieder von den Vereinen bei denen ich als Sportleiter zugeordnet bin

## Akzeptanzkriterien
Ich sehe in der Verwaltung nur meine Vereinsmitglieder

---
## Claude's Notizen / Ausführung
`list_mitglieder`, `get_mitglied`, `create_mitglied`, `update_mitglied`, `delete_mitglied` haben nun einen Sportleiter-Zweig: Filter auf `sportleiter_verein_ids(user)` (via `zugeordnete_vereine`). Neue Hilfsfunktionen `is_sportleiter()` und `sportleiter_verein_ids()` in `utils.py`.
