# TICKET-20260531-748: BUG-Ligaverantwortliche

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
In der Auswahl der Verantwortlichen Usern in der Liga bearbeitung möchte ich nur Benutzer die die Rolle Ligaleiter oder Admin besitzen

## Akzeptanzkriterien
Es werden nur Benutzer angezeigt, die Ligaleiter oder Admin sind

---
## Claude's Notizen / Ausführung
Frontend `ligen/[id]/+page.svelte`: `loadAll()` ruft jetzt `listUsersByGroup('Ligaleiter')` und `listUsersByGroup('Admin')` parallel auf (statt aller User), dedupliziert nach ID. Dadurch erscheinen im Verantwortlicher-Select nur Nutzer mit Ligaleiter- oder Admin-Rolle. Ligaleiter können diese Calls tätigen, weil sie `change_veranstaltung` besitzen (erlaubt Group-Filter im Backend).
