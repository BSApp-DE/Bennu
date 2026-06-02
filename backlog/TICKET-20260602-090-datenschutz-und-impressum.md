# TICKET-20260602-090: Datenschutz und Impressum

**Datum:** 2026-06-02
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
ich benötige im Footer noch 2 Links zu Datenschutz und Impressum. diese Links sollen über die ENv Variablen gesetzt werden.

## Akzeptanzkriterien
Ich sehe im Footer ein Link zum Impressum und zum Datenschutz

---
## Claude's Notizen / Ausführung
- `IMPRESSUM_URL` + `DATENSCHUTZ_URL` in `settings.py` via env vars (leer = kein Link)
- Beide URLs in `GET /api/config` exponiert (neben `allow_registration`)
- `ConfigStore` um `impressumUrl` + `datenschutzUrl` erweitert
- Footer in `+layout.svelte`: nur sichtbar wenn mind. eine URL gesetzt; Links öffnen in neuem Tab
- `.env.example` dokumentiert beide Variablen als kommentierte Beispiele
