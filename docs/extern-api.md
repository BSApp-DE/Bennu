# BSApp - Bennu — Externe App-Schnittstelle

REST-API unter `/api/extern/` für externe Anwendungen zur digitalen Treffererfassung am Schießstand (z. B. eine Smartphone-App).

**Base URL:** `https://<host>/api/extern`  
**Swagger UI:** `https://<host>/api/docs` (Tag: *Externe App (Treffererfassung)*)

---

## Authentifizierungsablauf

```
Ligaleiter                    Externe App                     API
    |                              |                            |
    |--- POST /wettkampftage/{id}/token -->                     |
    |<-- { code: "AB3K7M", valid_until } --                     |
    |                              |                            |
    |---- Code mündlich/QR ------> |                            |
    |                              |-- POST /extern/auth -----> |
    |                              |   { "code": "AB3K7M" }    |
    |                              |<-- { access_token, ... } - |
    |                              |                            |
    |                              |-- GET /extern/spielplan -> |
    |                              |   Authorization: Bearer …  |
    |                              |<-- [ Begegnungen ] ------- |
```

1. Der **Ligaleiter** erzeugt in der Verwaltungsoberfläche einen 6-stelligen **Einmal-PIN** für einen Wettkampftag (`POST /api/wettkampftage/{id}/token`). Der PIN ist **30 Minuten** gültig.
2. Der PIN wird an den Scorer weitergegeben (mündlich, QR-Code o. ä.).
3. Die **externe App** tauscht den PIN **einmalig** gegen einen eigenen Bearer-Token: `POST /api/extern/auth`. Danach ist der PIN verbraucht (zweites Einlösen → `401`).
4. Alle weiteren Requests senden den Token im Header: `Authorization: Bearer <token>`.
5. Der Token ist bis **23:59:59 Uhr des Tages nach dem Wettkampftag** gültig.
6. Pro Wettkampftag können **mehrere Apps** parallel verbunden sein (je eigener Token). Ein neuer PIN lässt bestehende Verbindungen unberührt; der Ligaleiter kann Verbindungen einzeln oder gesammelt trennen.

---

## Endpunkte

### `POST /api/extern/auth`

Tauscht einen Einmal-PIN gegen einen eigenen Bearer-Token (PIN wird verbraucht).

**Keine Authentifizierung erforderlich.**

**Request-Body:**
```json
{
  "code": "AB3K7M",
  "geraetename": "Tablet Halle"
}
```

**Response `200`:**
```json
{
  "access_token": "eyJhbGci...",
  "token_type": "Bearer",
  "expires_at": "2026-05-30T23:59:59+02:00",
  "wettkampftag_id": 42,
  "wettkampftag_tag": 1,
  "datum": "2026-05-29",
  "liga_name": "Testliga Recurve",
  "veranstaltung_name": "Runde 2026",
  "ortsname": "Schützenhaus Musterstadt",
  "geraetename": "Tablet Halle"
}
```

`geraetename` im Request ist optional (max. 80 Zeichen, wird getrimmt); fehlt er, vergibt die API `App n`. Ein unbekannter, abgelaufener oder bereits eingelöster PIN liefert `401` und zählt als Fehlversuch.

| Feld | Typ | Beschreibung |
|---|---|---|
| `geraetename` | string | Gerätename der Verbindung (Response) |
| `access_token` | string | Bearer-Token für alle weiteren Requests |
| `token_type` | string | Immer `"Bearer"` |
| `expires_at` | datetime | Ablaufzeitpunkt (ISO 8601, mit Zeitzone) |
| `wettkampftag_id` | int | ID des Wettkampftags (für interne Referenz) |
| `wettkampftag_tag` | int | Nummer des Wettkampftags (1, 2, …) |
| `datum` | date | Datum des Wettkampftags |
| `liga_name` | string | Name der Liga |
| `veranstaltung_name` | string | Name der Veranstaltung |
| `ortsname` | string | Veranstaltungsort |

**Fehler:**
| Status | Bedeutung |
|---|---|
| `401` | Ungültiger oder abgelaufener Code |
| `429` | Rate-Limit erreicht (100 Fehlversuche / 15 min pro IP) |

---

### `GET /api/extern/wettkampftag`

Gibt die vollständigen Details des Wettkampftags zurück, für den der Token ausgestellt wurde.

**Response `200`:**
```json
{
  "id": 42,
  "tag": 1,
  "datum": "2026-05-29",
  "ortsname": "Schützenhaus Musterstadt",
  "strasse": "Schützenweg 1",
  "plz": "12345",
  "ortsinfo": "Parkplatz hinter dem Gebäude",
  "beginn": "09:00",
  "liga_id": 7,
  "liga_name": "Testliga Recurve",
  "disziplin_name": "Recurve",
  "veranstaltung_name": "Runde 2026",
  "sportjahr": 2026
}
```

---

### `GET /api/extern/spielplan`

Gibt alle Begegnungen des Wettkampftags zurück.

Heim = ungerade Scheibennummer, Gast = gerade Scheibennummer.  
Die `id`-Felder der Matches werden für die Match-Endpunkte benötigt.

**Response `200`:**
```json
[
  {
    "nr": 1,
    "match_heim": {
      "id": 101,
      "nr": 1,
      "begegnung": 1,
      "scheibennummer": 1,
      "mannschaft": {
        "id": 5,
        "name": "BSC Musterstadt 1",
        "verein_name": "BSC Musterstadt"
      },
      "satzpunkte": null,
      "matchpunkte": null,
      "vorteil_heim": null,
      "stechen_ausstehend": false
    },
    "match_gast": {
      "id": 102,
      "nr": 1,
      "begegnung": 1,
      "scheibennummer": 2,
      "mannschaft": { "id": 6, "name": "SV Beispiel 2", "verein_name": "SV Beispiel" },
      "satzpunkte": null,
      "matchpunkte": null,
      "vorteil_heim": null,
      "stechen_ausstehend": false
    }
  }
]
```

`satzpunkte` / `matchpunkte` sind `null`, solange noch keine Ergebnisse vorliegen.

`stechen_ausstehend` ist `true`, wenn im **KO-Modus** (`Liga.modus == KOSYSTEM`) ein 5:5-Satzgleichstand vorliegt, aber noch kein Stechen-Ergebnis (`vorteil_heim`) erfasst wurde. Im Satzsystem bleibt ein 5:5-Gleichstand ein reguläres 1:1-Unentschieden — `stechen_ausstehend` ist dort immer `false`.

---

### `GET /api/extern/matches/{match_id}`

Gibt Details eines einzelnen Matches zurück — inklusive der aktuell gespeicherten Pfeilwerte und der für dieses Match verfügbaren Mannschaftsmitglieder.

**Response `200`:**
```json
{
  "id": 101,
  "nr": 1,
  "begegnung": 1,
  "scheibennummer": 1,
  "mannschaft": { "id": 5, "name": "BSC Musterstadt 1", "verein_name": "BSC Musterstadt" },
  "strafpunkte_satz1": 0,
  "strafpunkte_satz2": 0,
  "strafpunkte_satz3": 0,
  "strafpunkte_satz4": 0,
  "strafpunkte_satz5": 0,
  "satzpunkte": null,
  "matchpunkte": null,
  "vorteil_heim": null,
  "stechen_ausstehend": false,
  "mitglieder": [
    { "id": 201, "rueckennummer": 1, "name": "Max Mustermann" },
    { "id": 202, "rueckennummer": 2, "name": "Erika Musterfrau" },
    { "id": 203, "rueckennummer": 3, "name": "Hans Beispiel" }
  ],
  "passen": [
    { "mannschaftsmitglied_id": 201, "lfd_nr": 1, "ringzahl_pfeil1": 9, "ringzahl_pfeil2": 8 }
  ]
}
```

**Felder:**

| Feld | Typ | Beschreibung |
|---|---|---|
| `mitglieder[].id` | int | `mannschaftsmitglied_id` — wird beim Speichern verwendet |
| `mitglieder[].rueckennummer` | int\|null | Rückennummer des Schützen |
| `passen[].lfd_nr` | int | Laufende Satz-Nummer (1–5) |
| `passen[].ringzahl_pfeil1/2` | int\|null | Ringzahl (0–10), `null` = nicht erfasst |
| `strafpunkte_satz1–5` | int | Strafpunkte je Satz (Standard: 0) |
| `vorteil_heim` | bool\|null | Nur KO-Modus: Ergebnis des Stechens bei 5:5-Satzgleichstand (`true` = Heim-Mannschaft gewinnt das Stechen) |
| `stechen_ausstehend` | bool | `true`, solange im KO-Modus ein 5:5-Satzgleichstand ohne `vorteil_heim` besteht |

**Fehler:**
| Status | Bedeutung |
|---|---|
| `404` | Match nicht gefunden oder gehört nicht zu diesem Wettkampftag |

---

### `PATCH /api/extern/matches/{match_id}`

Speichert Pfeilwerte und Strafpunkte für ein Match — oder deklariert vorab die Schützenaufstellung ohne Pfeilwerte.

> **Wichtig:** Bestehende Passen werden **vollständig ersetzt**, nicht gemergt.

Satz- und Matchpunkte werden **automatisch berechnet**, sobald beide Matches einer Begegnung Passen mit vollständigen Werten haben.

> **Einschränkung:** Dieser Endpunkt ist nur am **Datum des Wettkampftags** aufrufbar. An allen anderen Tagen antwortet er mit `403`, auch wenn der Token selbst noch gültig ist.

> **KO-Modus — Stechen bei 5:5:** Ergibt die Berechnung beider Matches einer Begegnung einen 5:5-Satzgleichstand und die Liga ist im **KO-Modus**, muss zusätzlich `vorteil_heim` (`true`/`false`) übergeben werden — das Ergebnis des Stechens. Fehlt es, antwortet der Endpunkt mit `400`. Die bereits übermittelten Pfeilwerte bleiben dabei gespeichert; ein nachfolgendes `GET` zeigt `stechen_ausstehend: true`, bis `vorteil_heim` per erneutem `PATCH` nachgereicht wird. Im **Satzsystem** ist ein 5:5-Gleichstand ein reguläres 1:1-Unentschieden — `vorteil_heim` wird dort nicht benötigt.

#### Variante A — Schützenaufstellung vorab deklarieren (ohne Pfeilwerte)

Wenn `schuetzen_ids` belegt und `passen` leer ist (oder weggelassen wird), legt das Backend automatisch Null-Passen für alle 5 Sätze je Schützen an. Damit ist die Aufstellung persistiert — Pfeilwerte können später per erneutem `PATCH` mit `passen` nachgereicht werden.

- Die Reihenfolge der IDs in `schuetzen_ids` bestimmt die **Schussposition** (Index 0 = Position 1).
- Alle IDs müssen zur Mannschaft des Matches gehören — sonst `404`.

```json
{ "schuetzen_ids": [201, 202, 203] }
```

#### Variante B — Vollständige Begegnung mit Pfeilwerten

Wenn `passen` belegt ist, wird `schuetzen_ids` ignoriert. Immer alle Passen des Matches übergeben (vollständiges Ersetzen).

```json
{
  "strafpunkte_satz1": 0,
  "strafpunkte_satz2": 0,
  "strafpunkte_satz3": 0,
  "strafpunkte_satz4": 0,
  "strafpunkte_satz5": 0,
  "passen": [
    { "mannschaftsmitglied_id": 201, "lfd_nr": 1, "ringzahl_pfeil1": 9, "ringzahl_pfeil2": 8 },
    { "mannschaftsmitglied_id": 201, "lfd_nr": 2, "ringzahl_pfeil1": 10, "ringzahl_pfeil2": 9 },
    { "mannschaftsmitglied_id": 201, "lfd_nr": 3, "ringzahl_pfeil1": 8,  "ringzahl_pfeil2": 7 },
    { "mannschaftsmitglied_id": 201, "lfd_nr": 4, "ringzahl_pfeil1": 9,  "ringzahl_pfeil2": 9 },
    { "mannschaftsmitglied_id": 201, "lfd_nr": 5, "ringzahl_pfeil1": 10, "ringzahl_pfeil2": 8 },
    { "mannschaftsmitglied_id": 202, "lfd_nr": 1, "ringzahl_pfeil1": 7,  "ringzahl_pfeil2": 9 }
  ],
  "vorteil_heim": null
}
```

**Felder:**

| Feld | Typ | Beschreibung |
|---|---|---|
| `strafpunkte_satz1–5` | int | Strafpunkte je Satz (default: 0) |
| `schuetzen_ids` | list[int] | Variante A: Mannschaftsmitglied-IDs in Schussreihenfolge; erzeugt Null-Passen für alle 5 Sätze. Wird ignoriert wenn `passen` belegt. |
| `passen[].mannschaftsmitglied_id` | int | Variante B: ID aus `mitglieder[].id` |
| `passen[].lfd_nr` | int | Satznummer (1–5) |
| `passen[].ringzahl_pfeil1/2` | int\|null | Ringzahl 0–10, `null` = noch nicht erfasst |
| `vorteil_heim` | bool\|null | Nur relevant bei 5:5-Satzgleichstand im KO-Modus — Ergebnis des Stechens |

**Response `200`:** Identisch mit `GET /api/extern/matches/{match_id}`, inklusive berechneter Punkte.

**Fehler:**
| Status | Bedeutung |
|---|---|
| `400` | KO-Modus, 5:5-Satzgleichstand, aber `vorteil_heim` fehlt |
| `403` | Nicht am Datum des Wettkampftags |
| `404` | Match oder Mannschaftsmitglied nicht gefunden (auch: ID in `schuetzen_ids` gehört nicht zur Mannschaft) |

---

### `GET /api/extern/tabelle`

Gibt die aktuelle Gesamttabelle der Veranstaltung zurück (alle Wettkampftage).

**Response `200`:**
```json
[
  {
    "position": 1,
    "mannschaft_id": 5,
    "mannschaft_name": "BSC Musterstadt 1",
    "verein_id": 3,
    "verein_name": "BSC Musterstadt",
    "matchpunkte": 6,
    "matchpunkte_neg": 0,
    "satzpunkte_netto": 20,
    "satzpunkte_pos": 25,
    "satzpunkte_neg": 5
  }
]
```

---

### `PATCH /api/extern/app-link`

Setzt das URL-Template für QR-Codes auf den Schusszettel-PDFs. `{match_id}` im Template wird pro Schusszettel durch die jeweilige Match-ID ersetzt. Erlaubt sind nur `https://`-URLs (max. 500 Zeichen, ohne Leer-/Steuerzeichen), die `{match_id}` enthalten — sonst `422`. `null` oder ein leerer String entfernt das Template. Das Template gilt pro Wettkampftag, nicht pro App.

**Request-Body:**
```json
{ "app_link": "https://myapp.example.com/match/{match_id}" }
```

Mit `null` wird das Template entfernt — es erscheint dann kein QR-Code auf dem Schusszettel.

**Response `200`:**
```json
{ "app_link": "https://myapp.example.com/match/{match_id}" }
```

---

## Token-Verwaltung (Ligaleiter-API)

Diese Endpunkte sind Teil der internen API und erfordern einen gültigen **JWT-Login** mit entsprechender Berechtigung (`wettkampf.change_wettkampftag` oder Staff).

### `POST /api/wettkampftage/{id}/token`

Erzeugt einen neuen Einmal-PIN. Ersetzt nur den offenen PIN; bestehende Verbindungen bleiben gültig.

**Response `200`:**
```json
{ "code": "AB3K7M", "valid_until": "2026-05-29T10:30:00+02:00", "is_valid": true }
```

### `GET /api/wettkampftage/{id}/token`

Liest offenen PIN und alle Verbindungen. `404` nur, wenn weder PIN noch Verbindung existiert. Der Bearer-Token selbst wird nie ausgeliefert.

**Response `200`:**
```json
{
  "pin": { "code": "AB3K7M", "valid_until": "2026-05-29T10:30:00+02:00", "is_valid": true },
  "connections": [
    {
      "id": 7, "device_name": "Tablet Halle", "fingerprint": "A1F3",
      "connected_since": "2026-05-29T10:02:11+02:00", "last_active": "2026-05-29T11:15:00+02:00",
      "expires_at": "2026-05-30T23:59:59+02:00", "is_valid": true
    }
  ],
  "app_link": null
}
```

### `DELETE /api/wettkampftage/{id}/token`

Widerruft nur den offenen PIN (`204`; `404`, wenn keiner offen ist). Verbindungen bleiben bestehen.

### `DELETE /api/wettkampftage/{id}/verbindungen/{verbindung_id}`

Trennt eine App; ihr Bearer-Token ist sofort ungültig (`204`; `404`, wenn die Verbindung nicht zu diesem Wettkampftag gehört).

### `DELETE /api/wettkampftage/{id}/verbindungen`

Trennt alle Apps des Wettkampftags (`204`). Ein offener PIN bleibt bestehen.

---

## Zugangscode-Format

- **6 Zeichen**, Großbuchstaben + Ziffern (ohne leicht verwechselbare Zeichen: kein `0`, `O`, `1`, `I`)  
  Zeichensatz: `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`
- **Case-insensitive:** Die externe App darf den Code in Groß- oder Kleinschreibung senden.
- **Gültigkeit:** 30 Minuten ab Erzeugung, **einmal** einlösbar. Der daraus erzeugte Bearer-Token gilt bis 23:59:59 Uhr des Tages **nach** dem Wettkampftag.

---

## Brute-Force-Schutz

`POST /api/extern/auth` ist per IP-Adresse rate-limitiert:

- **Schwellwert:** 100 Fehlversuche innerhalb von 15 Minuten
- **Reaktion:** HTTP `429` für alle weiteren Versuche dieser IP bis zum Ablauf des Fensters
- **IP-Erkennung:** `X-Forwarded-For` (erster Eintrag) → Fallback `REMOTE_ADDR`

Der Schwellwert ist bewusst hoch gesetzt, da bei Wettkampftagen viele legitime Nutzer hinter derselben NAT-IP sitzen können.

---

## Fehlercodes (Übersicht)

| HTTP-Status | Bedeutung |
|---|---|
| `200` | Erfolg |
| `204` | Erfolg (kein Body) |
| `400` | KO-Modus: 5:5-Satzgleichstand ohne `vorteil_heim` (nur `PATCH /matches/{id}`) |
| `401` | Ungültiger/abgelaufener Code oder Token |
| `403` | Aktion außerhalb des erlaubten Zeitfensters (nur `PATCH /matches/{id}`) |
| `404` | Ressource nicht gefunden oder außerhalb des Token-Scopes |
| `422` | Validierungsfehler im Request-Body |
| `429` | Rate-Limit erreicht |

---

## Beispiel-Workflow (vollständig)

```bash
# 1. Code einlösen
TOKEN=$(curl -s -X POST https://example.com/api/extern/auth \
  -H "Content-Type: application/json" \
  -d '{"code": "AB3K7M"}' | jq -r .access_token)

# 2. Spielplan laden
curl https://example.com/api/extern/spielplan \
  -H "Authorization: Bearer $TOKEN"

# 3. Match-Details laden (match_id aus dem Spielplan)
curl https://example.com/api/extern/matches/101 \
  -H "Authorization: Bearer $TOKEN"

# 4a. Schützenaufstellung vorab deklarieren (ohne Pfeilwerte)
curl -X PATCH https://example.com/api/extern/matches/101 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"schuetzen_ids": [201, 202, 203]}'
# → 200, passen enthalten 15 Null-Einträge (3 Schützen × 5 Sätze)

# 4b. Pfeilwerte nachreichen (ersetzt die Null-Passen vollständig)
curl -X PATCH https://example.com/api/extern/matches/101 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "strafpunkte_satz1": 0, "strafpunkte_satz2": 0,
    "strafpunkte_satz3": 0, "strafpunkte_satz4": 0, "strafpunkte_satz5": 0,
    "passen": [
      {"mannschaftsmitglied_id": 201, "lfd_nr": 1, "ringzahl_pfeil1": 9, "ringzahl_pfeil2": 8},
      {"mannschaftsmitglied_id": 201, "lfd_nr": 2, "ringzahl_pfeil1": 10, "ringzahl_pfeil2": 9}
    ]
  }'

# 5. Aktuelle Tabelle abrufen
curl https://example.com/api/extern/tabelle \
  -H "Authorization: Bearer $TOKEN"
```

### KO-Modus: Stechen bei 5:5-Satzgleichstand

Wurden für beide Matches einer Begegnung Pfeilwerte übermittelt und ergibt sich ein 5:5-Satzgleichstand in einer **KO-System**-Liga, antwortet der letzte `PATCH`-Aufruf mit `400`, solange kein Stechen-Ergebnis vorliegt — die Pfeilwerte bleiben dabei gespeichert:

```bash
# Letzter PATCH-Aufruf vervollständigt die Begegnung → 5:5 → 400
curl -X PATCH https://example.com/api/extern/matches/102 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ "passen": [ ... ] }'
# → 400 { "detail": "Vorteil bei 5:5-Satzgleichstand erforderlich (KO-Modus)" }

# GET zeigt den Pending-Status an
curl https://example.com/api/extern/matches/102 \
  -H "Authorization: Bearer $TOKEN"
# → "satzpunkte": 5, "matchpunkte": null, "vorteil_heim": null, "stechen_ausstehend": true

# Stechen-Ergebnis nachreichen (gleiche Passen + vorteil_heim)
curl -X PATCH https://example.com/api/extern/matches/102 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ "passen": [ ... ], "vorteil_heim": true }'
# → 200, "matchpunkte": 0, "stechen_ausstehend": false (Heim-Match erhält "matchpunkte": 1)
```
