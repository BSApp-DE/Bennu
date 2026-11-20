# BSApp - Bennu

Digitale Ligaverwaltung für den Bogensport. Verwaltet den kompletten Wettkampfbetrieb einer Liga — von der Vereins- und Mannschaftsmeldung über die Durchführung am Wettkampftag (Startaufstellung, Spielplan, Trefferaufnahme) bis zur öffentlichen Ligatabelle und Statistik. Produktiv im Einsatz unter **[liga.bsapp.de](https://liga.bsapp.de)**, Anwenderdokumentation direkt in der App unter `/hilfe`.

## Was die App macht

**Kernentitäten:** Region → Verein → Mannschaft → Mannschaftsmitglied, sowie Liga → Veranstaltung (ein Liga-Sportjahr) → Wettkampftag. Details zur Fachlichkeit siehe [`FACHLICHKEIT.md`](FACHLICHKEIT.md).

**Wichtigste Features:**
- **Öffentliche Liga-Seiten** (kein Login) — Tabelle, Ergebnisse, Statistiken, Match-Details je Liga/Verein
- **Wettkampf-Durchführung** — Startaufstellung per Drag & Drop, automatische Spielplan-Generierung, Schusszettel-Erfassung mit Ausrichter-Zeitfenster (±1 Tag)
- **Externe App-API** für digitale Trefferaufnahme vor Ort (QR-Code/Zugangscode-Token statt Login)
- **PDF-Dokumente** — Rückennummern, Lizenzen, Setzliste, Urkunden, Mannschaftsschilder, Meldezettel, Ergebnisliste, Abrechnung — per Browser-Editor (PDFme) individuell anpassbar
- **Rollenbasierte Verwaltung** — Sportleiter (Verein), Ligaleiter (Liga/Region), Ausrichter (Wettkampftag), Admin
- **Internes Nachrichtensystem** inkl. Broadcasts an Rollen/Gruppen
- **MFA** (TOTP-App oder Mail-OTP) für Login und Django Admin
- **Automatisierte Backups** (DB + Media) mit S3- oder lokalem Storage

## Tech Stack

| Schicht | Technologie |
|---|---|
| Backend | Django 6 + Django Ninja (REST/OpenAPI) + django-ninja-jwt |
| Frontend | SvelteKit 2 + Svelte 5 (Runes Mode) + TypeScript + Bootstrap 5 / Sveltestrap |
| Datenbank | SQLite (Dev) · PostgreSQL (Prod via docker-compose) |
| Hintergrund-Jobs | Huey + Redis (Backups, Mail-Rate-Limiting) |
| PDF-Erstellung | PDFme (Browser-Editor + Merge-Endpoints im Backend) |
| Auth | JWT — Access-Token im Memory, Refresh-Token als HttpOnly Cookie; optional TOTP- oder Mail-MFA |

---

## Schnellstart (Entwicklung)

### Voraussetzungen

- Python 3.14+
- Node.js 24+
- Redis (nur für Huey-Worker nötig — `manage.py`-Befehle laufen auch ohne)

### 1. Umgebungsvariablen

```bash
cp .env.example .env
# SECRET_KEY eintragen (Pflicht):
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_roles      # Standard-Rollen anlegen (idempotent)
python manage.py runserver       # http://localhost:8000
```

API-Docs (Swagger UI): `http://localhost:8000/api/docs`
Django Admin: `http://localhost:8000/django-admin/` (Trailing Slash erforderlich)

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Der Vite Dev-Server proxied `/api` und `/media` automatisch auf Port 8000.

---

## Docker (Produktion)

```bash
# .env anlegen und SECRET_KEY setzen
docker compose up --build
```

Vier Services: `app` (Django + ausgeliefertes SvelteKit-SPA, ein Container), `db` (PostgreSQL), `redis` (Broker für Huey) und `worker` (Huey-Consumer für geplante Backups + Mail-Rate-Limiting).

```bash
# Einzelner Container (ohne Compose, ohne Backup-Worker):
docker build -t bsapp-liga .
docker run -p 8000:8000 \
  -e SECRET_KEY=dein-key \
  -e ALLOWED_HOSTS=meinserver.de \
  bsapp-liga
```

---

## Wichtige Befehle

### Backend

```bash
python manage.py migrate
python manage.py seed_roles          # Rollen synchronisieren (nach Modell-Änderungen)
python manage.py createsuperuser     # Admin-User anlegen (braucht zusätzlich is_staff=True)
python manage.py check               # Django System-Checks
python manage.py test accounts wettkampf vereinsverwaltung user_management  # Alle Tests
python manage.py test accounts       # Tests für eine App ausführen
```

Coverage (CI-Schwelle 70%):

```bash
SECRET_KEY=... python -m coverage run --source=. \
  --omit="*/migrations/*,*/tests/*,manage.py,*/management/commands/seed_*.py" \
  manage.py test accounts wettkampf vereinsverwaltung user_management einstellungen homepage
python -m coverage report --fail-under=70
```

### Frontend

```bash
npm run dev               # Entwicklungsserver
npm run build              # Produktions-Build
npm run check               # TypeScript + Svelte Typ-Prüfung
npm run lint                # ESLint + Prettier (nur prüfen)
npm run format               # Code automatisch formatieren
npm test                     # Vitest — alle Unit-Tests
npm run test:watch           # Vitest im Watch-Mode
npm run test:coverage        # Vitest mit Coverage-Report
npm run test:e2e             # Playwright E2E (Dev-Server muss vorher laufen)
npm run test:e2e:ui          # Playwright UI-Runner
```

---

## Projektstruktur

```
bsapp-liga/
├── backend/
│   ├── backend/              # Django-Projektkonfiguration (settings, urls, api)
│   ├── accounts/             # Auth: Login, Register, MFA (TOTP + Mail-OTP), Profil,
│   │                         # Passwort vergessen/ändern, Einladungs-Registrierung
│   ├── user_management/      # Benutzerverwaltung + Rollen-/Rechteverwaltung (Admin)
│   ├── vereinsverwaltung/    # Vereine, Vereinsmitglieder, Regionen, Vereins-Einladungen
│   ├── wettkampf/            # Kern-Domäne: Liga, Veranstaltung, Wettkampftag,
│   │                         # Mannschaft, Spielplan, Passen, Druckvorlagen, Externe App-API
│   ├── einstellungen/        # Globale Key-Value-Einstellungen (Sportjahr, SMTP, …)
│   ├── homepage/             # Konfigurierbare Startseiten-Widgets
│   ├── nachrichten/          # Internes Nachrichtensystem (User-zu-User + Broadcasts)
│   ├── backup_manager/       # Automatisierte DB-/Media-Backups (Huey-Job) + Admin-Restore-UI
│   └── requirements.txt
│
├── frontend/
│   └── src/
│       ├── lib/
│       │   ├── api/          # Typisierte API-Wrapper (auth, wettkampf, public, admin, …)
│       │   ├── components/   # Wiederverwendbare Komponenten (DataTable, PermGuard, …)
│       │   ├── stores/       # Svelte 5 Runes Stores (auth.svelte.ts, toast.svelte.ts)
│       │   └── i18n/         # Übersetzungen DE + EN (svelte-i18n)
│       └── routes/           # SvelteKit File-Based Routing
│           ├── ligen/        # Öffentliche Liga-Seiten (kein Login)
│           ├── vereine/      # Öffentliche Vereins-Seiten (kein Login)
│           ├── einladung/    # Registrierung via Vereins-Einladungs-Token
│           ├── verwaltung/   # Geschützte Verwaltungs-Seiten (Stammdaten, Benutzer, …)
│           ├── durchfuehrung/ # Wettkampf-Durchführung + Schusszettel
│           ├── nachrichten/  # Internes Nachrichtensystem
│           └── beamer/       # Vollbild-Anzeige für Veranstaltungen (Leinwand/Beamer)
│
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── CLAUDE.md                 # Technische Konventionen für Claude Code
├── FACHLICHKEIT.md           # Fachliche Domänenlogik und Geschäftsregeln
└── styleguide.md              # Design- und UI-Styleguide
```

---

## Rollen & Berechtigungen

Rollen werden per `python manage.py seed_roles` angelegt (idempotent).

| Rolle | Verantwortlichkeit |
|---|---|
| **Sportleiter** | Verwaltet einen Verein — Mitglieder, Mannschaften, Anmeldungen |
| **Ligaleiter** | Verwaltet eine Liga — Veranstaltungen, Wettkampftage, Phasenwechsel |
| **Ausrichter** | Trefferaufnahme am Wettkampftag (Lesezugriff + Schusszettel) |
| **Admin** | Darf alles — benötigt zusätzlich `is_staff=True` am User |

---

## Umgebungsvariablen

| Variable | Pflicht | Default | Beschreibung |
|---|---|---|---|
| `SECRET_KEY` | **ja** | — | Django Secret Key — App startet nicht ohne ihn |
| `DEBUG` | nein | `False` | In Entwicklung auf `True` setzen |
| `ALLOWED_HOSTS` | nein | `localhost,127.0.0.1` | Kommagetrennte erlaubte Hosts |
| `ALLOW_REGISTRATION` | nein | `False` | Öffentliche Registrierung erlauben |
| `CORS_ALLOWED_ORIGINS` | nein | — | Frontend-URL für CORS (Dev: `http://localhost:5173`) |
| `TRUSTED_PROXY_HOPS` | nein | `1` | Anzahl vertrauenswürdiger Reverse-Proxys (steuert `X-Forwarded-For`-Auswertung fürs Rate-Limiting) |
| `CACHE_BACKEND` | nein | `LocMemCache` | Cache-Backend (Redis/Memcached für Multi-Worker-Prod, auch MFA-Token-Cache) |
| `CACHE_LOCATION` | nein | — | Cache-URL, z. B. `127.0.0.1:11211` |
| `DB_ENGINE` | nein | SQLite | z. B. `django.db.backends.postgresql` |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | nein | — | Datenbank-Verbindung |
| `REDIS_URL` | nein | `redis://localhost:6379/0` | Broker für Huey (Backups, Mail-Rate-Limiting) |
| `FRONTEND_URL` | nein | `http://localhost:5173` | Öffentliche Frontend-URL, u. a. für Einladungs-/Reset-Links in E-Mails |
| `EMAIL_BACKEND` / `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` / `EMAIL_USE_TLS` / `DEFAULT_FROM_EMAIL` | nein | Konsolen-Backend | SMTP-Konfiguration für Produktion |
| `MAIL_RATE_LIMIT` / `MAIL_RATE_LIMIT_WINDOW_SECONDS` | nein | kein Limit | Drosselung für nicht-zeitkritische Mails (MFA-Codes bleiben ungedrosselt) |
| `IMPRESSUM_URL` / `DATENSCHUTZ_URL` | nein | — | Footer-Links (leer = kein Link) |
| `SECURE_SSL_REDIRECT` | nein | — | Nur aktivieren, wenn Django HTTPS direkt terminiert (nicht hinter Reverse-Proxy) |
| `TELEGRAM_BOT_TOKEN` | nein | — | Bot-Token von @BotFather; ohne ihn ist der Telegram-Kanal vollständig deaktiviert. Wird nie geloggt |
| `TELEGRAM_WEBHOOK_SECRET` | bei Telegram | — | Geheimes Token, das Telegram im Header `X-Telegram-Bot-Api-Secret-Token` mitschickt (sonst 403) |
| `TELEGRAM_BOT_USERNAME` | bei Telegram | — | Öffentlicher Bot-Name (ohne `@`) für die Abo-Links; über `GET /api/config` ans Frontend geliefert |
| `BACKUP_STORAGE_BACKEND` | nein | `local` | `local` oder `s3` |
| `BACKUP_DIR` | nein | — | Backup-Zielverzeichnis (nur `local`) |
| `BACKUP_DB_DUMP_METHOD` | nein | `dumpdata` | `dumpdata` (DB-agnostisch) oder `pg_dump` (nur Postgres) |
| `BACKUP_INCLUDE_MEDIA` | nein | `True` | Media-Dateien mitsichern |
| `BACKUP_RETENTION_COUNT` / `BACKUP_RETENTION_DAYS` | nein | — | Aufbewahrungsregeln für alte Backups |
| `BACKUP_CRON` | nein | — | Zeitplan für den `worker`-Service (Cron-Syntax) |
| `BACKUP_S3_*` | nein | — | Nur bei `BACKUP_STORAGE_BACKEND=s3` (zusätzlich `boto3` nötig) |

Telegram: Webhook registrieren mit `python manage.py telegram_set_webhook`; lokal ohne öffentliche URL (nur `DEBUG=True`) `python manage.py telegram_poll`. Vor dem Produktivbetrieb die [Datenschutz-Checkliste](docs/datenschutz-telegram.md) abarbeiten.

Details siehe `.env.example` (vollständig kommentiert) und `CLAUDE.md`.
