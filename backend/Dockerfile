# Doctor Motors backend - production image (Linux). The same image runs the web process (gunicorn) and the
# periodic jobs (python -m config.scheduler); only the command differs - see ../docker-compose.yml.
#   docker build -t doctor-motors-backend backend

# ---- build stage: wheels are compiled here, the compilers stay out of the final image ----
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---- runtime stage: small, no compilers, unprivileged user ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings \
    PRIVATE_MEDIA_ROOT=/app/private_media
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app && useradd --system --gid app --home /app app
WORKDIR /app
COPY --from=build /wheels /wheels
RUN pip install /wheels/* && rm -rf /wheels
COPY --chown=app:app . .
# collectstatic needs settings that load; the key below exists only during this build step.
RUN DJANGO_SECRET_KEY=build-only BFF_SHARED_SECRET=build-only python manage.py collectstatic --noinput \
    && mkdir -p /app/media /app/private_media && chown -R app:app /app/media /app/private_media /app/staticfiles
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health/ || exit 1
# Workers: about 2 x CPU cores + 1 per container; tune with WEB_CONCURRENCY. --max-requests recycles workers.
CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers ${WEB_CONCURRENCY:-4} --timeout 30 --graceful-timeout 30 --max-requests 2000 --max-requests-jitter 200 --forwarded-allow-ips='*' --access-logfile -"]
