#!/bin/sh
# Apply migrations (including the pgvector extension) before starting the given command.
# The Celery worker sets RUN_MIGRATIONS=false so only the web service migrates.
set -e
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    python manage.py migrate --noinput
fi
exec "$@"
