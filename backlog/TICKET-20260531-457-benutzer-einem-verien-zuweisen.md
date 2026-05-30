# TICKET-20260531-457: Benutzer einem Verien zuweisen

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Um Sportleiter und Ausrichter richtig berechtigen zu können müssen diese einem Verien zugehörig sein. 

## Akzeptanzkriterien
Ich möchte einem Verein ein Benutzer zuordnen können. Ein Benutzer kann mehreren Vereinen zugehörig sein. Ein Verein kann mehrere Benutzer zugeordnet haben.

---
## Claude's Notizen / Ausführung
Neues n:m-Feld `Verein.mitarbeiter` (ManyToManyField → AUTH_USER_MODEL, Migration 0005). Drei neue API-Endpoints auf `/vereine/{id}/benutzer` (GET/POST/{user_id}/DELETE/{user_id}), abgesichert mit `change_verein` + Ligaleiter-Region-Check. Frontend: neue Karte "Zugeordnete Benutzer" auf der Verein-Detailseite; Dropdown zeigt Ligaleiter/Sportleiter/Ausrichter-User (via group-Filter), bereits zugeordnete User ausgeblendet.
