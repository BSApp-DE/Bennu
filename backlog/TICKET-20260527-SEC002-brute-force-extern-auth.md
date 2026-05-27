# TICKET-20260527-SEC002: Kein Rate-Limiting auf /extern/auth (Brute-Force-Risiko)

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Mittel
**Status:** Open

## Beschreibung

Der Endpunkt `POST /api/extern/auth` hat `auth=None` und kein Rate-Limiting:

```python
# backend/wettkampf/extern_api.py
@route.post('/auth', response=ExternAuthResponse, auth=None, ...)
def auth(self, request, data: ExternAuthRequest):
    try:
        wt_token = WettkampftagToken.objects.get(code=data.code.upper().strip())
    except WettkampftagToken.DoesNotExist:
        raise HttpError(401, 'Ungültiger Zugangscode')
```

Der 6-stellige Code besteht aus dem Zeichensatz `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (32 Zeichen), also 32^6 = ~1 Mrd. Kombinationen. Da keine Anfragen begrenzt werden, kann ein Angreifer systematisch Codes durchprobieren, um Zugriff auf laufende Wettkampftag-Daten zu erlangen.

Zwar läuft der Token nach 23:59 Uhr des Folgetages ab, das Zeitfenster während eines Wettkampftages ist aber ausreichend für automatisierte Angriffe.

## Akzeptanzkriterien

- Nach N fehlgeschlagenen Versuchen pro IP (z.B. 10 in 5 Minuten) wird der Endpunkt temporär gesperrt (429 Too Many Requests)
- Erfolgreiche Logins sind von der Sperre ausgenommen

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*
