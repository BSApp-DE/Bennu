#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py createcachetable 2>/dev/null || true
python manage.py seed_roles
python manage.py seed_disziplinen
python manage.py seed_druckvorlagen
python manage.py collectstatic --noinput

exec gunicorn backend.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 2 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    --capture-output \
    --log-level info