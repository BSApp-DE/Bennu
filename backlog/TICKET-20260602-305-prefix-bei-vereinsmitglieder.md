# TICKET-20260602-305: Prefix bei Vereinsmitglieder

**Datum:** 2026-06-02
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Wenn ich ein neues Vereinsmitglied anlege möchte ich, dass dieser bei der Mitgliednummer automatisch das Kürzel des Vereins als Prefix erhält. Dies soll vor dem Eingabeled stehen. Nutze hierfür die Bootstrap input-group-text. Achte darauf, wenn ich den Schützen editiere muss die Vorhandene Mitgliedsnummer aufgeteilt werden in prefix und eigendliche nummer

## Akzeptanzkriterien
Ich sehe beim anlegen eines Vereinsmitglieds, den Kürzel des Vereins als Prefix

---
## Claude's Notizen / Ausführung
- Frontend: `mitgliedsnummerSuffix` ($state) + `mitgliedsnummerPrefix` ($derived aus gewähltem Verein) statt `mitgliedsnummer`
- Bootstrap `input-group` mit `input-group-text` vor dem Eingabefeld
- Beim Laden (Edit): Mitgliedsnummer aufteilen — wenn sie mit dem Vereins-Identifier beginnt, Suffix = Rest; sonst kompletter alter Wert
- Bei Vereins-Wechsel im Dropdown: Prefix aktualisiert sich live via `$derived`
- Beim Speichern: `mitgliedsnummer = prefix + suffix` zusammengesetzt
