# TICKET-20260527-475: Durchgeführte Wettkampftage markieren

**Datum:** 2026-05-27
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Wenn ich in der Durchführung bin, möchte ich sehen welche Wettkampftage bereits durchgeführt wurden sodass ich mich schnell zurecht finde

## Akzeptanzkriterien
es gibt ein badget, welcher wettkampftag bereits alle matches eingetragen hat und welche teilweise und welche keine

---
## Claude's Notizen / Ausführung

**Ansatz:** Statt eines separaten API-Calls pro Wettkampftag werden die Match-Zählungen direkt in den bestehenden `GET /wettkampftage`-Endpunkt eingebaut — kein extra Request nötig.

**Backend (`backend/wettkampf/`):**
- `schemas.py`: `WettkampftagSchema` um `total_matches: int = 0` und `scored_matches: int = 0` erweitert
- `api.py`: `_wettkampftag_out()` gibt beide Felder aus; prüft via `getattr` ob Annotation vorhanden ist (Fallback auf direkten DB-Count für Einzelabfragen)
- `api.py` `list_wettkampftage`: Queryset mit `annotate(_total_matches=Count('matches'), _scored_matches=Count(..., filter=Q(matchpunkte__isnull=False)))` — vermeidet N+1-Queries

**Frontend (`frontend/src/routes/durchfuehrung/+page.svelte`):**
- Hilfsfunktion `matchStatus(t)` → `'kein_spielplan' | 'offen' | 'teilweise' | 'fertig'`
- Neue Spalte „Spielplan" in der Tabelle mit 4 Badge-Varianten (Bootstrap Subtle-Farben):
  - **Kein Spielplan** — grau (`bg-secondary-subtle`) wenn `total_matches == 0`
  - **Offen** — rot (`bg-danger-subtle`) wenn kein einziges Match eingetragen
  - **Teilweise** — gelb (`bg-warning-subtle`) mit Fortschritt „X/Y Begegnungen" (÷2 wegen heim+gast Rows)
  - **Fertig** — grün (`bg-success-subtle`) wenn alle Matches eingetragen

**i18n:** Keys `durchfuehrung.status_*` in `de.json` und `en.json` ergänzt.
