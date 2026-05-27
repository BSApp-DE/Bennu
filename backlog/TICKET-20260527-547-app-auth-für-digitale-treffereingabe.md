# TICKET-20260527-547: App Auth für Digitale Treffereingabe

**Datum:** 2026-05-27
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte über einen kurzen einmal Code eine Authorisierung für einen Wettkampftag an eine weitere App übergeben. Die Authorisierung soll so ablaufen, dass ich diesen Code generieren lassen kann, dieser kode dann in der andern App eingebe, diese sich dann ein JWT oder ähnliche Authorisierung holt und somit Ergebnisse schreiben und Informationen einholen kann. Der JWT soll einen Tag nach dem Wettkampftag auslaufen. Die Berechtitungen sind geich die eines Ausrichters. Sinn dieser zweiten App ist es, die Treffer nicht mehr auf einen Schusszettel mit einem stift einzutragen sondern dies über ein Smartphone. Diese digitale Treffereingabe ist nicht bestandteil dieser App es wird aber definierte API Endpunkte sowie eine Doku hierzu benötigt. Dies soll später dan veröffentlicht werden, sodass jeder eine eigene Anwendung dazu schreiben kann.

## Akzeptanzkriterien
Ich kann Codes erstellen und die zweite App kann sich darüber die nötigen Berechtigungen holen. Die Benötigten API Endpunkte existieren und sind sauber definiert und dokumentiert.

---
## Claude's Notizen / Ausführung

### Umsetzung

**Modell** (`backend/wettkampf/models.py`):
- `WettkampftagToken` — OneToOne zu `Wettkampftag`; speichert 6-stelligen Anzeigescode, 64-Zeichen Bearer-Token, Ablaufzeit (23:59 Uhr des Folgetages), `created_by`.
- `create_for(wettkampftag, user)` — Factory-Methode; generiert Code und Token sicher per `secrets`.
- `is_valid` — Property; vergleicht `timezone.now()` mit `expires_at`.

**Migration** (`backend/wettkampf/migrations/0009_wettkampftagtoken.py`): Legt das Modell an.

**Externe API** (`backend/wettkampf/extern_api.py`):
- `ExternTokenAuth(HttpBearer)` — validiert Bearer-Token gegen DB.
- `POST /api/extern/auth` — tauscht Code gegen Token; `auth=None`.
- `GET /api/extern/wettkampftag` — Wettkampftag-Details (scoped auf Token).
- `GET /api/extern/spielplan` — alle Begegnungen mit Match-IDs.
- `GET /api/extern/matches/{id}` — Match-Details inkl. Passen + Mannschaftsmitglieder.
- `PATCH /api/extern/matches/{id}` — Passen speichern (delete+create) + Punkte neu berechnen.

**Token-Verwaltungs-Endpunkte** (in `WettkampftagController`):
- `POST /api/wettkampftage/{id}/token` — Code erzeugen/erneuern (Berechtig.: `change_wettkampftag`).
- `GET /api/wettkampftage/{id}/token` — aktuellen Code lesen (Berechtig.: `view_wettkampftag`).
- `DELETE /api/wettkampftage/{id}/token` — Code widerrufen.

**Frontend** (`frontend/src/routes/durchfuehrung/[tag_id]/+page.svelte`):
- Neue Karte „App-Zugangscode" am Ende der Durchführungsseite (nur für `canManage`).
- Zeigt den Code groß an + Ablaufstatus; Buttons: Code erzeugen, neu generieren, widerrufen.

**i18n**: alle Keys in `de.json` und `en.json` eingetragen.
