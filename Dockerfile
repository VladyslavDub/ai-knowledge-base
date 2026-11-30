# Backend image: Django + DRF served by Gunicorn, static files by WhiteNoise.
# The React frontend build stage is added in stage 5.

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/ ./

# Static files are collected at build time; these values are used only for this step.
RUN SECRET_KEY=build-only-key DEBUG=False python manage.py collectstatic --noinput

# /app/media is created here so the named volume mounted over it is writable by the app user.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/media && chown -R app /app
USER app

EXPOSE 8000
ENTRYPOINT ["sh", "./docker-entrypoint.sh"]
CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --access-logfile -"]
