# Stage 1: Build SvelteKit frontend
FROM node:24-alpine AS frontend-builder
WORKDIR /frontend

# Version/Build-Datum aus CI-Pipeline (siehe .github/workflows/ci.yml, Job build-and-push). Nur zum
# Stempeln der Changelog-Überschrift für DIESES Image gebraucht (siehe unten) — Defaults
# greifen bei lokalem `docker build` ohne --build-arg, dann bleibt "## Unreleased" stehen.
ARG APP_VERSION=dev
ARG APP_BUILD_DATE=

COPY frontend/package*.json frontend/.npmrc ./
RUN npm ci
COPY frontend/ .

# Baut nur das jeweilige Image-Artefakt um, NICHT das Git-Repo: die Überschrift
# "## Unreleased" in der Changelog-Quelle wird nur in dieser Kopie (die gleich zu
# statischen Seiten kompiliert wird) durch die tatsächliche Build-Version ersetzt, damit
# eine laufende Instanz nie "Unreleased" für einen bereits veröffentlichten Stand zeigt.
# Der separate, dauerhafte Git-Stamp (neue leere "## Unreleased"-Sektion + Versions-Historie
# im Repo) läuft unverändert durch den `/changelog`-Skill beim nächsten Feature-Start
# (Issue #53 Folgefix, siehe CLAUDE.md). Ohne gesetztes APP_BUILD_DATE (lokaler Build) bleibt
# die Quelle unangetastet.
# Kein `0,/regex/`-Adressbereich (GNU-sed-Erweiterung) — node:24-alpine liefert BusyBox-sed,
# das diese Adressform stillschweigend ignoriert (Exit 0, keine Änderung, kein Build-Fehler).
# Einfaches s/// genügt: "## Unreleased" kommt in der Quelle exakt einmal als eigene
# Zeile vor.
RUN if [ -n "$APP_BUILD_DATE" ]; then \
      sed -i "s/^## Unreleased\$/## v${APP_VERSION} - ${APP_BUILD_DATE}/" content/changelog/changelog.md; \
    fi

RUN npm run build

# Stage 2: Django backend (serves API + built frontend)
FROM python:3.14-slim
WORKDIR /app

# Version/Build-Datum aus CI-Pipeline (siehe .github/workflows/ci.yml, Job build-and-push) — Defaults
# greifen bei lokalem `docker build` ohne --build-arg (z.B. Security-Scan-Job).
ARG APP_VERSION=dev
ARG APP_BUILD_DATE=

# apt-get upgrade holt Debian-Security-Patches fürs Basis-Image (z.B. util-linux
# CVE-2026-53612/53613/53614/53615, fixed in 2.41.5-0+deb13u1) — ohne das würde jeder
# Trivy-Scan die im Basis-Image vorinstallierten Pakete als verwundbar melden, obwohl
# ein Fix bereits im Debian-Security-Repo verfügbar ist.
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    libcairo2 \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-xlib-2.0-0 \
    libffi8 \
    shared-mime-info \
    fonts-liberation \
  && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
# pip/setuptools kommen mit veralteten Versionen aus dem Basis-Image (python:3.14-slim) —
# pip vendort intern eine eigene msgpack-Kopie (GHSA-6v7p-g79w-8964, auch pip 26.2.1 noch
# 1.1.2), setuptools bringt CVE-2025-47273 (Path Traversal in PackageIndex) mit. Ein Upgrade
# behebt das nicht zuverlässig; zur Laufzeit werden beide nicht gebraucht. Daher nach dem
# requirements-Install entfernen (verkleinert zudem die Angriffsfläche des Images).
RUN pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y pip setuptools wheel

COPY backend/ .
COPY --from=frontend-builder /frontend/build/ /app/frontend_build/

ENV PYTHONUNBUFFERED=1
ENV FRONTEND_BUILD_DIR=/app/frontend_build
ENV DJANGO_SETTINGS_MODULE=backend.settings
ENV APP_VERSION=$APP_VERSION
ENV APP_BUILD_DATE=$APP_BUILD_DATE

EXPOSE 8000

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Fixe UID/GID (nicht "nächste freie") — /app/media und /app/backups sind auf dem Prod-Server
# Bind-Mounts auf Host-Pfade (/srv/bsapp-liga/media, /srv/bsapp-liga/backups), aktuell root-owned
# vom bisherigen Root-Container. Beim ersten Deploy dieses Images muss dort einmalig
# `chown -R 1000:1000 /srv/bsapp-liga/media /srv/bsapp-liga/backups` auf dem Host laufen, sonst
# schlägt der Schreibzugriff auf bestehende Uploads/Backups mit "Permission denied" fehl.
# staticfiles betrifft das nicht — kein Mount, wird bei jedem Start per entrypoint.sh
# (collectstatic) neu geschrieben.
RUN groupadd -g 1000 appuser && useradd -u 1000 -g appuser -M -s /usr/sbin/nologin appuser \
    && mkdir -p /app/media /app/backups /app/staticfiles \
    && chown -R appuser:appuser /app

USER appuser

ENTRYPOINT ["/entrypoint.sh"]