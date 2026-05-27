# TICKET-20260527-SEC004: Kein Dateigrößen-Limit bei Uploads (DoS-Risiko)

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Mittel
**Status:** Open

## Beschreibung

Die Upload-Endpunkte für Liga-Logos und Liga-Dateien validieren den Dateityp, aber **nicht die Dateigröße**:

```python
# backend/wettkampf/api.py:218 (upload_logo)
allowed = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}
if logo.content_type not in allowed:
    raise HttpError(400, 'Ungültiges Dateiformat...')
# Keine Größenprüfung!
l.logo = logo
l.save()

# backend/wettkampf/api.py:246 (upload_datei)
# Analog — kein file.size-Check
```

Ein Benutzer mit `wettkampf.change_liga`-Berechtigung kann beliebig große Dateien hochladen und damit den Festplattenspeicher des Servers erschöpfen. Dies gilt besonders für PDFs (`upload_datei`), für die keine obere Grenze besteht.

Auch Django's Standard-`DATA_UPLOAD_MAX_MEMORY_SIZE` (2,5 MB) greift hier nicht zuverlässig, da `UploadedFile` bei größeren Dateien auf Disk ausgelagert wird.

## Akzeptanzkriterien

- Logo-Upload: max. 2 MB
- Datei-Upload (PDFs etc.): max. 10 MB
- Überschreitung gibt HTTP 400 mit verständlicher Fehlermeldung zurück
- Limit im Frontend vor dem Upload geprüft (frühe Rückmeldung), im Backend als harte Grenze durchgesetzt

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*
