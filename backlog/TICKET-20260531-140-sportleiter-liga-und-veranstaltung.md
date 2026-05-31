# TICKET-20260531-140: SPORTLEITER- Liga und Veranstaltung

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Im Menüpunkt Verwaltung benötige ich die beiden Menüpunkte Liga und Veranstaltung nicht. Ich verwalte als Sportleiter nur meinen Verein mit den Mitgleidern

## Akzeptanzkriterien
Ich sehe als Sportleiter in der Verwaltung nur Vereine und Vereinsmitglieder

---
## Claude's Notizen / Ausführung
`canSeeLigen` und `canSeeVeranstaltungen` in `/verwaltung/+page.svelte` von permission-basiert (`view_liga`) auf gruppenbasiert (`hasGroup('Ligaleiter')`) umgestellt. Sportleiter hat die View-Permissions, braucht die Kacheln aber nicht.
