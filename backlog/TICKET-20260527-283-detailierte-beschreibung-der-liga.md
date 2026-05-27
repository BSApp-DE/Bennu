# TICKET-20260527-283: Detailierte Beschreibung der Liga

**Datum:** 2026-05-27
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte gerne bei meiner Liga Mehr Informationen in die Beschreibung schreiben. Hier möchte ich Informationen zur Ausrichtung, sonstige nützliche informationen darstellen. Weiterhin möchte ich auch noch PDF und Bilddateien zum Download bereitstellen.

## Akzeptanzkriterien
* möglichkeit zum Datei Up-/Download 
* WYSIWYG Editro für das Beschreibungsfeld der Liga. 
* Docker-Compose muss die Dateiuploads persistieren sowie postresql also DB Verwenden

---
## Claude's Notizen / Ausführung

### WYSIWYG-Editor (TipTap)
- Paket: `@tiptap/core` + `@tiptap/starter-kit` (v3)
- Neue Komponente: `frontend/src/lib/components/RichTextEditor.svelte`
  - Toolbar mit Bold, Italic, H2, H3, Bullet-/Nummernliste, Undo/Redo (Bootstrap-Buttons)
  - Bindable `value`-Prop (HTML-String), `readonly`-Prop für Nur-Lese-Ansicht
  - `onMount` initialisiert den Editor, Cleanup via Rückgabefunktion
  - `$effect` synchronisiert externe Wertänderungen (loadData-Reset)
- Im Liga-Formular: `<textarea>` ersetzt durch `<RichTextEditor bind:value={beschreibung} />`
- Auf der öffentlichen Liga-Seite: `{@html liga.beschreibung}` mit eigenem `.rich-content`-CSS-Scope
- Backend: `Liga.beschreibung` TextField — `max_length=500` entfernt (Migration 0008)

### Datei-Upload/Download (`LigaDatei`)
- Neues Django-Model `LigaDatei` (liga FK, name, datei FileField `liga_dateien/`, uploaded_at)
- Migration 0008 legt das Modell und die Feldänderung an
- Backend-Endpoints im `LigaController`:
  - `POST /ligen/{id}/dateien` — Upload (PDF, JPG, PNG, WebP, SVG, GIF)
  - `DELETE /ligen/{id}/dateien/{datei_id}` — Löschen (inklusive Datei vom Dateisystem)
- `get_liga` (auth + public) prefetcht `dateien` und liefert sie mit
- Frontend-Verwaltungsseite: Dateiliste + Upload-Formular (optionaler Bezeichner)
- Öffentliche Liga-Seite: Download-Buttons im Überblick-Tab

### Docker-Compose & PostgreSQL
- `docker-compose.yml`: PostgreSQL 17-Service (`db`), zwei Volumes (`pg_data`, `media_data`)
- `settings.py`: Auto-Erkennung per `DB_ENGINE`-Env-Var — SQLite bleibt Standard für lokale Entwicklung
- `requirements.txt`: `psycopg2-binary==2.9.10` hinzugefügt
