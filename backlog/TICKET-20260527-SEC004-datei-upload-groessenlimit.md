# TICKET-20260527-SEC004: Kein Dateigrößen-Limit bei Uploads (DoS-Risiko)

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Mittel
**Status:** Done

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

## Akzeptanzkriterien

- Logo-Upload: max. 2 MB
- Datei-Upload (PDFs etc.): max. 10 MB
- Überschreitung gibt HTTP 400 mit verständlicher Fehlermeldung zurück
- Limit im Frontend vor dem Upload geprüft (frühe Rückmeldung), im Backend als harte Grenze durchgesetzt

---
## Claude's Notizen / Ausführung

**Backend** — `file.size`-Check nach Content-Type-Check in allen 4 Upload-Endpunkten:
- `wettkampf/api.py`: `upload_logo` (≤ 2 MB), `upload_datei` (≤ 10 MB)
- `vereinsverwaltung/api.py`: `upload_region_logo` (≤ 2 MB), `upload_logo` für Verein (≤ 2 MB)
- Überschreitung → HTTP 400 mit Klartextmeldung

**Frontend** — Client-seitige Prüfung vor dem API-Call in allen 3 Verwaltungsseiten:
- `verwaltung/ligen/[id]/+page.svelte`: Logo + Datei
- `verwaltung/regionen/+page.svelte`: Logo
- `verwaltung/vereine/[id]/+page.svelte`: Logo

**i18n**: Neue Keys `logo_error_size` und `datei_error_size` in DE + EN eingetragen; Hint-Texte auf korrekte Limits aktualisiert (2 MB / 10 MB).

Nebenbefund behoben: `vereine.logo_*`-Keys fehlten komplett in der `vereine`-Sektion der i18n-Dateien (Logo-Labels auf der Vereins-Detailseite waren leer).
