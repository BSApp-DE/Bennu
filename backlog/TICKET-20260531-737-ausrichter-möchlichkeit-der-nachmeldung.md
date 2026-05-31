# TICKET-20260531-737: AUSRICHTER-Möchlichkeit der Nachmeldung

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als ausrichter muss ich für den Wettkampftag für den ich Ausrichter bin Nachmeldungen anlegen können. Hierfür benötige ich in der Durchführung die Karte Nachmeldung

## Akzeptanzkriterien
Ich sehe die Karte Nachmeldung, kann ein vorhandenes Mitglied des Vereins der Mannscahft hinzufügen und kann ein neues Mitglied anlegen. Diese Rechte habe ich nur in der Zeit +- 1 Tag um meinen Wettkampftag herum.

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*

canNachmelden(): Ligaleiter/Staff immer; Ausrichter nur wenn wettkampftag.datum ±1 Tag. Nachmeldung-Karte jetzt hinter canNachmelden() statt canManage.