# TICKET-20260531-237: AUSRICHTER-Zu viel rechte

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als ausrichter darf ich den Spielplan nicht anpassen. Weder erstellen noch löschen.

## Akzeptanzkriterien
Ich sehe keine Löschen buttons oder Erstellen Buttons in der Durchführung.

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*

Neues `canManageSpielplan = is_staff || hasGroup(Ligaleiter)` in der Durchführungs-Detailseite. Spielplan-Erstellen/-Löschen und Startaufstellung-Drag-Drop explizit rollenbasiert abgesichert.