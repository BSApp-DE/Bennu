# TICKET-20260531-609: SPORTLEITER-Keine Durchführung

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ein Sportleiter benötigt den Punkt durchführung nicht. Die Beiden Buttons mit den Druckdaten für Lizenz und Rückennummer soll zur Mannschaft kommen. Die buttons sollen aber auch in der durchführung bleiben.

## Akzeptanzkriterien
Ich sehe als Sportleiter die Durchführung nicht, da ich hierauf keine Rechte habe. In den Mannschaft details habe ich zwei Buttons in denen ich für diese Mannschaft die Lizenzen und Rückennummern downloaden kann.

---
## Claude's Notizen / Ausführung
Navbar: `showDurchfuehrungLink` auf `is_staff || hasGroup('Ligaleiter') || hasGroup('Ausrichter')` — Sportleiter ausgeschlossen. PDF-Buttons: Neuer Backend-Endpoint `GET /mannschaften/{id}/print/{lizenzen|rueckennummern}` + `build_*_fuer_mannschaft()` in `print_views.py`. Frontend: Buttons in der Mannschaft-Zeile der Verein-Detailseite, nur bei Veranstaltungs-Zuordnung sichtbar.
