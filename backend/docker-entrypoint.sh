#!/bin/sh
# Apply migrations (including the pgvector extension) before starting the given command.
# The Celery worker sets RUN_MIGRATIONS=false so only the web service migrates.
# With SEED_DEMO=true the demo account and sample documents are created (idempotent: documents
# that are already indexed are skipped, so this costs no AI quota on later deploys).
set -e
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    python manage.py migrate --noinput
fi
if [ "${SEED_DEMO:-false}" = "true" ]; then
    python manage.py seed_demo || echo "seed_demo failed; the app starts anyway (run it again later)."
fi
exec "$@"
