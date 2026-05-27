# TICKET-20260527-SEC002: Kein Rate-Limiting auf /extern/auth (Brute-Force-Risiko)

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Mittel
**Status:** Done

## Beschreibung

Der Endpunkt `POST /api/extern/auth` hat `auth=None` und kein Rate-Limiting. Der 6-stellige Code (32^6 ≈ 1 Mrd. Kombinationen) konnte ohne Einschränkung durchprobiert werden.

## Akzeptanzkriterien

- Nach N fehlgeschlagenen Versuchen pro IP wird der Endpunkt temporär gesperrt (429 Too Many Requests)
- Erfolgreiche Logins sind von der Sperre ausgenommen

---
## Claude's Notizen / Ausführung

**Analyse:** Per-Code-Lockout (Option A) schützt nicht gegen Brute-Force, weil jeder Versuch
einen anderen Code-String sendet und kein DB-Objekt zum Zählen existiert. IP-Rate-Limiting
(Option B) ist der richtige Mechanismus — mit großzügigem Schwellwert wegen Shared-IP-Szenario
(mehrere Nutzer hinter demselben Vereins-WLAN).

**Implementierung (`backend/wettkampf/extern_api.py`):**
- `_get_client_ip()`: liest `HTTP_X_FORWARDED_FOR` (Proxy) oder `REMOTE_ADDR`
- `_check_rate_limit()`: prüft Cache-Zähler, wirft HTTP 429 bei ≥ 100 Fehlversuchen
- `_record_failed_attempt()`: inkrementiert Zähler mit 15-Minuten-TTL
- Zähler wird nur bei **Fehlversuchen** erhöht (falscher Code, abgelaufener Code)
- Erfolgreiche Auth berührt den Zähler nicht

**Schwellwert:** 100 Fehlversuche / 15 Minuten pro IP
- Bei 20 Nutzern × 3 Tippfehler = 60 Versuche → noch Luft
- Angreifer: ~6,7 req/s → ~1700 Jahre für alle Kombinationen

**`backend/backend/settings.py`:** `CACHES`-Block ergänzt mit `LocMemCache` als Default.
Über Env-Variable `CACHE_BACKEND` / `CACHE_LOCATION` auf Redis/Memcached umstellbar
(empfohlen bei mehreren Gunicorn-Worker-Prozessen, damit der Zähler prozessübergreifend gilt).

**`.env.example`:** Cache-Konfiguration dokumentiert.
