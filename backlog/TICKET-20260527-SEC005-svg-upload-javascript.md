# TICKET-20260527-SEC005: SVG-Upload ermöglicht eingebettetes JavaScript

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Mittel
**Status:** Done

## Beschreibung

SVG-Dateien werden bei Logo- und Datei-Uploads als erlaubter Typ akzeptiert. SVG ist XML und kann `<script>`-Tags sowie Inline-Event-Handler enthalten.

## Akzeptanzkriterien

- Option A: SVG aus den erlaubten Upload-Typen entfernen (Logo: JPG/PNG/WebP/GIF; Dateien: PDF/JPG/PNG/WebP/GIF)
- Option B: Hochgeladene SVGs werden serverseitig bereinigt
- Der `Content-Disposition: attachment`-Header für Liga-Dateien wird gesetzt

---
## Claude's Notizen / Ausführung

**Gewählte Lösung:** Hybrid — SVG→PNG für Logos, SVG komplett entfernt für Dateien, Download-Endpunkt mit `Content-Disposition: attachment`.

**Backend `wettkampf/api.py` und `vereinsverwaltung/api.py`:**
- `cairosvg` installiert (Rust-basierter SVG-Renderer, führt kein JS aus)
- `_svg_to_png()` Helper: rendert SVG zu PNG, max. 1000×1000 px, `unsafe=False` (blockiert externe Referenzen → kein SSRF)
- Logo-Upload in allen 3 Endpunkten: SVG wird transparent zu PNG konvertiert, Nutzer merkt nichts
- Datei-Upload: `image/svg+xml` aus Allowlist entfernt
- Neuer Endpunkt `GET /ligen/{liga_id}/dateien/{datei_id}/download`: sendet Datei mit `Content-Disposition: attachment` — Browser öffnet nicht im Tab, sondern lädt herunter
- `cairosvg==2.9.0`, `cairocffi==1.7.1`, `defusedxml==0.7.1` zu `requirements.txt`

**Frontend:**
- Verwaltungsseite: Datei-`accept`-Attribut ohne `image/svg+xml`
- Verwaltungsseite + öffentliche Liga-Seite: Datei-Links zeigen auf `/api/ligen/{id}/dateien/{id}/download` statt direkt auf `/media/...`
- i18n Hint-Texte aktualisiert (SVG entfernt aus Datei-Hinweis)
