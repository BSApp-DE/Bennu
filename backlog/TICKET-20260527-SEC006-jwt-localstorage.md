# TICKET-20260527-SEC006: JWT-Tokens in localStorage (XSS-Angriffsfläche)

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Niedrig
**Status:** Open

## Beschreibung

Access- und Refresh-Token werden in `localStorage` gespeichert:

```typescript
// frontend/src/lib/stores/auth.svelte.ts:53, 68-69
localStorage.setItem('access_token', access);
localStorage.setItem('refresh_token', tokens.refresh);
```

`localStorage` ist für jedes JavaScript auf der gleichen Origin lesbar. Sollte eine XSS-Lücke in der Anwendung ausgenutzt werden (z.B. via SEC-001), kann ein Angreifer die Tokens direkt auslesen und Requests im Namen des eingeloggten Nutzers stellen — auch nachdem die XSS-Lücke geschlossen wurde, solange der Token noch gültig ist (Access: 15 min, Refresh: 7 Tage).

**Hinweis:** Dieses Ticket hat nur dann praktische Relevanz, wenn eine XSS-Lücke vorhanden ist. Mit Behebung von SEC-001 sinkt die Dringlichkeit. Der Vollständigkeit halber dokumentiert.

## Akzeptanzkriterien

- Tokens werden in `HttpOnly`-Cookies gespeichert (nicht via JavaScript lesbar)
- Die Backend-API akzeptiert den Token aus dem Cookie alternativ zum `Authorization`-Header
- Token-Refresh funktioniert weiterhin automatisch

**Alternativ (leichter umzusetzen):** Nur den Refresh-Token in einem HttpOnly-Cookie speichern; Access-Token bleibt im Memory (kein localStorage), geht beim Reload verloren und wird via Refresh erneuert.

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*
