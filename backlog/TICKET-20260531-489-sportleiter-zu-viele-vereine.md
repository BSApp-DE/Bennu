# TICKET-20260531-489: SPORTLEITER-Zu viele Vereine

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Sportleiter darf ich nur die Vereine in der Verwaltung sehen, denen ich als Sportleiter zugeordnet bin.

## Akzeptanzkriterien
Ich sehe nur die Vereine bei denen ich als Sportleiter zugeordnet bin

---
## Claude's Notizen / Ausführung
`list_vereine`, `get_verein`, `update_verein` haben nun einen Sportleiter-Zweig: Filter auf `sportleiter_verein_ids(user)`. Ligaleiter-Zweig bleibt unverändert (regionsbasiert).
