# TICKET-20260531-619: BUG-Löschen eines Veriensmitglieds

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
beim Löschen eines Vereinsmitglied, welches in einer Mannschaft ist taucht ein 500 Fehler auf

## Akzeptanzkriterien
Ich kann das Mitglied nicht löschen, aber es wird Anonymisiert, sodass ein löschen nach DSGVO möglich ist. Beim Anonymisierne darf gerne verwiesen werden, dass es sich um eine DSGVO Löschung handelt.

---
## Claude's Notizen / Ausführung
`delete_mitglied` fängt jetzt `ProtectedError` ab (Mitglied in Mannschaft → FK PROTECT). Statt 500 wird das Mitglied DSGVO-konform anonymisiert (Vorname/Nachname/Geburtsdatum/Mitgliedsnummer überschrieben, user=null) und der Endpoint gibt 200 + {status: anonymisiert, message} zurück. Bei normaler Löschung weiter 204. Frontend zeigt gelbe Warnung + lädt Liste neu.
