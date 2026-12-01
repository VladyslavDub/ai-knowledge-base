# Stage 1: build the React frontend.
FROM node:22-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Django + DRF served by Gunicorn; static files (including the React build) by WhiteNoise.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/ ./
# Matches the default FRONTEND_DIST (BASE_DIR.parent / "frontend" / "dist").
COPY --from=frontend /frontend/dist /frontend/dist

# Static files are collected at build time; these values are used only for this step.
RUN SECRET_KEY=build-only-key DEBUG=False python manage.py collectstatic --noinput

# /app/media is created here so the named volume mounted over it is writable by the app user.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/media && chown -R app /app
USER app

EXPOSE 8000
ENTRYPOINT ["sh", "./docker-entrypoint.sh"]
# The timeout covers an AI call with retries on rate limits (AI_REQUEST_TIMEOUT x AI_MAX_RETRIES with
# backoff); with Gunicorn's 30 s default the worker was killed and the user got a 500 instead of a 503.
CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --threads ${GUNICORN_THREADS:-4} --timeout ${GUNICORN_TIMEOUT:-120} --access-logfile -"]
