# TICKET-20260602-576: Regionprefix bei Verein

**Datum:** 2026-06-02
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Wenn ich einen Verein anlege/Bearbeite soll das Kürzel den Prefix der Region bekommen. Wenn ich eine Mannschaft in der Region Stuttgartt (DWT71) anlege soll das Kürzel beginnen mit DWT71. Dies soll auch im Frontend ersichtlich sein. Setze Das Prefix vor das Textfeld. Weiterhin muss die Einschränkung von min 8 Zeichen fallen, da das Kürzel durch das Prefix bereits eindeutig ist. Nutze hierfür die Bootstrap input-group-text. Achte bei einer änderung darauf, dass die Vereinsmitglieder das Vereinskürzel als Prefix in ihrer Mitgliednummer haben. Dies muss bei einer änderung angepasst werden.

## Akzeptanzkriterien
Wenn ich ein verein anlege sehe ich im Frontend vor dem Kürzel das Kürzel der Region die ich ausgewählt habe. Beim Speichern wird beides zusammengefügt. Wenn ein Verein die Region wechselt muss das Kürzel dementsprechend angepasst werden.

---
## Claude's Notizen / Ausführung
- Frontend: `identifierSuffix` ($state) + `identifierPrefix` ($derived aus gewählter Region) statt `identifier`
- Bootstrap `input-group` mit `input-group-text` vor dem Eingabefeld; min-8-Beschränkung entfernt
- Beim Laden (Edit): Identifier wird aufgeteilt — wenn er mit dem Regionskürzel beginnt, wird der Rest als Suffix angezeigt; sonst der komplette alte Wert
- Beim Speichern: `identifier = prefix + suffix` zusammengesetzt
- Backend `update_verein`: bei Identifier-Änderung werden alle Vereinsmitglieder-Mitgliedsnummern per `bulk_update` kaskadiert (altes Prefix → neues Prefix)
