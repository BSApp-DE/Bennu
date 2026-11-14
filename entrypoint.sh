#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py createcachetable 2>/dev/null || true
python manage.py seed_roles
python manage.py seed_disziplinen
python manage.py seed_druckvorlagen

# Trainings-/Schulungsinstanz (Issue #57): No-Op im normalen Produktionspfad, da
# TRAINING_INSTANCE_NAME dort nie gesetzt ist. Nur docker-compose.training.yml setzt sie.
if [ -n "$TRAINING_INSTANCE_NAME" ]; then
    python manage.py seed_training
fi

python manage.py collectstatic --noinput

# Worker-Timeout als Variable: Django kennt ihn (GUNICORN_TIMEOUT) und begrenzt KI_TIMEOUT darunter
# (Security-Review M2, Issue #159) — ein längerer KI-Aufruf würde sonst den Worker abschießen.
export GUNICORN_TIMEOUT="${GUNICORN_TIMEOUT:-30}"

exec gunicorn backend.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 2 \
    --timeout "$GUNICORN_TIMEOUT" \
    --access-logfile - \
    --error-logfile - \
    --capture-output \
    --log-level info