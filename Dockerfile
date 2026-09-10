# Stage 1: Build SvelteKit frontend
FROM node:24-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json frontend/.npmrc ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# Stage 2: Django backend (serves API + built frontend)
FROM python:3.14-slim
WORKDIR /app

# Version/Build-Datum aus CI-Pipeline (siehe .gitlab-ci.yml build-and-push) — Defaults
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
# pip vendort intern eine eigene msgpack-Kopie (GHSA-6v7p-g79w-8964), setuptools bringt
# CVE-2025-47273 (Path Traversal in PackageIndex) mit. Explizites Upgrade vor dem
# requirements-Install behebt beide, ohne requirements.txt selbst anzufassen.
RUN pip install --no-cache-dir --upgrade pip setuptools \
    && pip install --no-cache-dir -r requirements.txt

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