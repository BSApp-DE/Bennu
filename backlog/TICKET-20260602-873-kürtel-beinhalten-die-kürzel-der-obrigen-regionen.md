# TICKET-20260602-873: Kürtel beinhalten die Kürzel der obrigen Regionen

**Datum:** 2026-06-02
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Die Kürzel von Regionen beinhalten immer die Kürzel der obrigen Regionen. Wenn ich eine neue Region anlege bekommt diese als Prefix die Kürzel der obrigen regionen. Beispiel: Ich lege die Region Stuttgart (ST) unterhalb von Württemberg (WT) unterhalb von DSB (D) an. Bekommt dies den  Kürzel DWTST 

## Akzeptanzkriterien
Ich muss bei einer Region nur das eigene Kürzel eingeben und erhalte ein Kürzel mit Prefrix

---
## Claude's Notizen / Ausführung
- `Region.get_volles_kuerzel()` Methode im Model berechnet das hierarchische Kürzel iterativ (ohne N+1)
- `_compute_volles_kuerzel_map()` Precompute-Helper im API-Layer für N+1-freie Listenabfragen
- `RegionSchema` + `VereinSchema` erweitert um `region_kuerzel_volles: str`
- Django Admin zeigt volles Kürzel als `readonly_field` + in `list_display`
- Frontend-Interface `Region` erweitert um `region_kuerzel_volles`
