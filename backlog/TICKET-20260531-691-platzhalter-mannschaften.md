# TICKET-20260531-691: Platzhalter Mannschaften

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Wenn in einer Liga nicht genügend Mannschaften vorhanden sind, soll es platzhalter Mannschaften geben. Die möchte ich bei der Mannschaftsmeldung über einen Button einfügen können. Dies ist wichtig, um bei der Durchführung keine Fehler zu bekommen. Bei einer 8er liga mit 7 mannschaften soll 1 Platzhalter Mannschaft aufgefüllt werden bei einer 6er mit 5 auch eine. Hier müssen auch Schützen vorhanden sein. Sodass alles, selbst die Schusszetteleingabe keine Fehler wirft.

## Akzeptanzkriterien
Ich kann die Mannschaft über einen Button hinzufügen

---
## Claude's Notizen / Ausführung
Neuer Endpoint `POST /veranstaltungen/{id}/platzhalter`: legt automatisch einen Platzhalter-Verein `PLATZ-R{region_id}` in der Region der Liga an (idempotent via get_or_create), erstellt eine Mannschaft direkt in der Veranstaltung und verknüpft 3 Platzhalter-Vereinsmitglieder als Mannschaftsmitglieder. Frontend: Neuer Button 'Platzhalter' neben 'Aus Pool anmelden' — nur aktiv wenn Veranstaltung nicht voll.
