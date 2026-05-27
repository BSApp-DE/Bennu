# TICKET-20260527-SEC006: JWT-Tokens in localStorage (XSS-Angriffsfläche)

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Niedrig
**Status:** Done

## Beschreibung

Access- und Refresh-Token wurden in `localStorage` gespeichert und waren damit für jedes JavaScript auf der gleichen Origin lesbar.

## Akzeptanzkriterien

- Tokens werden in `HttpOnly`-Cookies gespeichert (nicht via JavaScript lesbar)
- Token-Refresh funktioniert weiterhin automatisch

---
## Claude's Notizen / Ausführung

**Gewählte Lösung:** Refresh-Token in `HttpOnly`-Cookie, Access-Token nur im Memory.

**Backend `accounts/api.py`:**
- Drei neue Endpunkte:
  - `POST /auth/login`: Authentifiziert via `authenticate()`, setzt `refresh_token`-Cookie, gibt `{access}` zurück
  - `POST /auth/token-refresh`: Liest Cookie, validiert via `RefreshToken(token_str)`, rotiert Cookie, gibt neues `{access}` zurück
  - `POST /auth/token-logout`: Löscht Cookie (204)
- Cookie-Attribute: `HttpOnly=True`, `Secure=True` (prod), `SameSite=Lax`, `Path=/api/auth/`, `Max-Age=7d`
- `response: HttpResponse` wird von Django Ninja als Spezialparameter injiziert → `response.set_cookie()` möglich ohne HttpResponse direkt zurückzugeben
- Django-ninja-jwt `NinjaJWTDefaultController` bleibt für Swagger-Kompatibilität registriert, Frontend nutzt ihn nicht mehr

**Backend `settings.py`:**
- `CORS_ALLOW_CREDENTIALS = True` — nötig damit der Browser HttpOnly-Cookies cross-origin (Dev: :5173 → :8000) setzt/sendet

**Frontend `auth.ts`:** `login`, `cookieRefresh`, `cookieLogout` auf neue Endpunkte umgestellt; `TokenPair`-Interface entfernt

**Frontend `client.ts`:** `credentials: 'include'` global gesetzt — Cookie wird durch `Path=/api/auth/` automatisch nur an Auth-Endpunkte gesendet

**Frontend `auth.svelte.ts`:**
- `refreshToken`-State entfernt
- `localStorage`-Zugriffe komplett entfernt
- `init()` ruft immer `tryRefresh()` auf (Access-Token lebt nur im Memory, wird bei jedem Seitenaufruf per Cookie erneuert)
- `logout()` ruft `cookieLogout()` auf (löscht Cookie serverseitig)
