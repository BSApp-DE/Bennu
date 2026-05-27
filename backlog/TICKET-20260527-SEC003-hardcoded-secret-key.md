# TICKET-20260527-SEC003: Hardcoded SECRET_KEY-Fallback in settings.py

**Datum:** 2026-05-27
**Typ:** Security
**Priorität:** Mittel
**Status:** Done

## Beschreibung

In `backend/backend/settings.py` ist ein unsicherer Fallback-Wert für den `SECRET_KEY` hartcodiert:

```python
# backend/backend/settings.py:11
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-$m(%ix36xjrde!ltppj9=kbon25w1&z^fn2l@7#+&^&)lmx%r2')
```

Ist die Umgebungsvariable `SECRET_KEY` nicht gesetzt (z.B. vergessene Konfiguration beim Deployment), läuft die Anwendung mit diesem öffentlich bekannten Schlüssel. Der `SECRET_KEY` wird u.a. für die Signierung von JWT-Tokens, Sessions und CSRF-Tokens verwendet. Mit dem bekannten Schlüssel kann ein Angreifer gültige Tokens fälschen.

Dasselbe gilt für `DEBUG`:

```python
# backend/backend/settings.py:12
DEBUG = os.getenv('DEBUG', 'True') == 'True'
```

Der Standardwert `True` bedeutet: Wird `DEBUG` nicht explizit auf `False` gesetzt, sind im Fehlerfall vollständige Stack-Traces mit Dateiinhalten, Datenbankqueries und Umgebungsvariablen öffentlich sichtbar.

## Akzeptanzkriterien

- `SECRET_KEY` hat **keinen** Fallback-Wert — fehlt die Env-Variable, startet Django nicht (expliziter Fehler)
- `DEBUG` hat den Standardwert `False` — muss für Entwicklung explizit auf `True` gesetzt werden
- `.env.example` dokumentiert beide Variablen mit Hinweisen zur sicheren Generierung

---
## Claude's Notizen / Ausführung

**`backend/backend/settings.py`:**
- `SECRET_KEY` wird ohne Fallback aus der Umgebung gelesen; fehlt die Variable, wirft Django beim Start einen `RuntimeError`
- `DEBUG` default auf `'False'` geändert — muss in `.env` explizit auf `True` gesetzt werden

**`.env.example`** neu angelegt im Repo-Root mit:
- Hinweis zur Generierung eines sicheren `SECRET_KEY` (via `get_random_secret_key()`)
- Alle relevanten Variablen mit sicheren Standardwerten dokumentiert
