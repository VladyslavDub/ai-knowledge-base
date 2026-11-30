#!/bin/sh
# Apply migrations (including the pgvector extension) before starting the given command.
set -e
python manage.py migrate --noinput
exec "$@"
