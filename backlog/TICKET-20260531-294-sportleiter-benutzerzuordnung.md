# TICKET-20260531-294: SPORTLEITER-Benutzerzuordnung

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Sportleiter möchte ich die zugeordneten Benutzer zu meinem Verein sehen und verwalten können. bedeutet Ausrichter und Sportleiter hinzufügen und entfernen könnnen

## Akzeptanzkriterien
Ich sehe die bereits zugeordneten benutzer zu meinem Verein und kann neue hhinzufügen und vorhandene entfernen

---
## Claude's Notizen / Ausführung
`list/add/remove_verein_benutzer` ließen nur `is_staff` und Ligaleiter durch. Refactored zu `_check_benutzer_permission()` mit Sportleiter-Zweig: darf auf Vereine in `zugeordnete_vereine` zugreifen. Das Frontend zeigte die Sektion bereits, der API-Call scheiterte aber an 403.
