# BSApp-Liga

Digitale Ligaverwaltung für den Bogensport. Verwaltet Vereine, Mannschaften, Veranstaltungen und Wettkampftage — inklusive Live-Durchführung, Schusszettel-Erfassung und öffentlicher Ligatabelle.

## Tech Stack

| Schicht | Technologie |
|---|---|
| Backend | Django 6 + Django Ninja (REST/OpenAPI) + django-ninja-jwt |
| Frontend | SvelteKit 2 + Svelte 5 (Runes Mode) + TypeScript + Bootstrap 5 |
| Datenbank | SQLite (Dev) · PostgreSQL (Prod via docker-compose) |
| PDF-Generierung | WeasyPrint |
| Auth | JWT — Access-Token im Memory, Refresh-Token als HttpOnly Cookie |

---

## Schnellstart (Entwicklung)

### Voraussetzungen

- Python 3.12+
- Node.js 22+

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

Die App läuft als einzelner Container: Django serviert die REST-API und das SvelteKit-SPA (statisch gebaut). PostgreSQL läuft als separater Service.

```bash
# Einzelner Container (ohne Compose):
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
python manage.py test accounts       # Tests für eine App ausführen
```

### Frontend

```bash
npm run dev          # Entwicklungsserver
npm run build        # Produktions-Build
npm run check        # TypeScript + Svelte Typ-Prüfung
npm run lint         # ESLint + Prettier (nur prüfen)
npm run format       # Code automatisch formatieren
```

---

## Projektstruktur

```
bsapp-liga/
├── backend/
│   ├── backend/              # Django-Projektkonfiguration (settings, urls, api)
│   ├── accounts/             # Auth: Login, Register, Profil, Passwortwechsel
│   ├── user_management/      # Benutzerverwaltung + Rollenverwaltung (Admin)
│   ├── vereinsverwaltung/    # Vereine, Vereinsmitglieder, Regionen
│   ├── wettkampf/            # Kern-Domäne: Liga, Veranstaltung, Wettkampftag,
│   │                         # Mannschaft, Spielplan, Passen, Externe App-API
│   ├── einstellungen/        # Globale Key-Value-Einstellungen (Sportjahr, SMTP)
│   └── requirements.txt
│
├── frontend/
│   └── src/
│       ├── lib/
│       │   ├── api/          # Typisierte API-Wrapper (auth, wettkampf, public, …)
│       │   ├── components/   # Wiederverwendbare Komponenten (DataTable, PermGuard, …)
│       │   ├── stores/       # Svelte 5 Runes Stores (auth.svelte.ts)
│       │   └── i18n/         # Übersetzungen DE + EN
│       └── routes/           # SvelteKit File-Based Routing
│           ├── ligen/        # Öffentliche Liga-Seiten (kein Login)
│           ├── vereine/      # Öffentliche Vereins-Seiten (kein Login)
│           ├── verwaltung/   # Geschützte Verwaltungs-Seiten
│           └── durchfuehrung/ # Wettkampf-Durchführung + Schusszettel
│
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── CLAUDE.md                 # Technische Konventionen für Claude Code
└── FACHLICHKEIT.md           # Fachliche Domänenlogik und Geschäftsregeln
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
| `CACHE_BACKEND` | nein | `LocMemCache` | Cache-Backend (Redis/Memcached für Multi-Worker-Prod) |
| `CACHE_LOCATION` | nein | — | Cache-URL, z. B. `127.0.0.1:11211` |
| `DB_ENGINE` | nein | SQLite | z. B. `django.db.backends.postgresql` |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | nein | — | Datenbank-Verbindung |
