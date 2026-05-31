# TICKET-20260531-521: AUSRICHTER-Nur zugewiesener Wettkampftag

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Ausrichter möchte ich nur den mir zugewiesenen Wettkampftag in der Durchführung sehen. Mir zugewiesen läuft über die Zuweisung des Vereins als Ausrichter zu einem Wettkampftag. Der Button Durchführen darf für mich erst erscheinen, wenn der Ligaleiter den Spielpaln generiert hat.

## Akzeptanzkriterien
Ich sehe nur die Wettkampftage, für die ich verantwortlich bin.

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*

Backend: is_ausrichter() + ausrichter_verein_ids() in utils.py; list_wettkampftage filtert Ausrichter auf Wettkampftage ihres Vereins (ausrichter_id__in). Frontend: Durchführen-Button nur wenn Spielplan existiert.