# Deploying the backend

Development stays on Windows with `run.bat` / `stop.bat`. A server runs Linux, so production uses the Docker
image in `backend/Dockerfile` and the stack in `docker-compose.yml` - the same files work on Windows with
Docker Desktop (WSL2), so what you test is what the server runs.

## The stack

| Service | What it runs | How many |
|---|---|---|
| `db` | PostgreSQL 16 (volume `pgdata`) | 1 |
| `redis` | shared cache and rate-limit counters (nothing in it needs a backup) | 1 |
| `release` | `migrate` + `createcachetable` - a one-off step before each new version | run on demand |
| `web` | gunicorn, `WEB_CONCURRENCY` workers (about 2 x cores + 1) | 1 or more |
| `jobs` | `python -m config.scheduler` - outbox, notifications, expiries, late fees | exactly 1 |
| `proxy` | nginx: serves `/media/` (car photos), passes the rest to `web` | 1 |

Private uploads (ID documents, damage photos) live in the `private_media` volume and are only ever streamed by
the API after checking who asks. Put TLS in front of `proxy` (the platform's load balancer, or certbot).

## First start

1. `cp backend/.env.example backend/.env` and fill it in for production:
   `DJANGO_DEBUG=false`, a long random `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DB_PASSWORD`,
   `BFF_SHARED_SECRET` (the same value as the web app's server), `SETTINGS_ENCRYPTION_KEY` (a Fernet key -
   it encrypts national ids, licence numbers and two-step sign-in secrets; **back it up apart from the
   database**: without it those fields cannot be read), Stripe keys, email, `SENTRY_DSN`, and the HTTPS block.
2. Put `DB_PASSWORD=...` (the same value) in a `.env` next to `docker-compose.yml` for the `db` service.
3. `docker compose run --rm release`
4. `docker compose up -d --build`
5. Check: `curl http://localhost:8080/health/` and `/ready/` answer `{"status": "ok"}`.

A new version: `docker compose build && docker compose run --rm release && docker compose up -d`.
Migrations are written expand-then-contract (add, backfill, then remove in a later release), so the old
version keeps working while the new one starts.

## Seeing what it does

- Logs go to stdout: `docker compose logs -f web jobs`. Every line carries the request id, which is also
  returned to the caller in `X-Request-ID` - ask a customer for it and search the logs.
- Errors go to Sentry when `SENTRY_DSN` is set, tagged with the request id; no personal data is sent.
- `/health/` (process up) is the container's health check; `/ready/` (database and cache answer) is what a
  load balancer should route on.

## Backups

`deploy/backup.sh` writes a dated folder with the database (`pg_dump -Fc`), both upload volumes and a
checksum file, checks that the dump can be read, and deletes folders older than `KEEP_DAYS` (14). Run it
daily from cron on the server and copy the folder **off the server** (object storage or another machine):

```
15 3 * * *  cd /srv/doctor-motors && sh deploy/backup.sh >> /var/log/doctor-motors-backup.log 2>&1
```

Keep `SETTINGS_ENCRYPTION_KEY` (or `DJANGO_SECRET_KEY` when that key is empty) in a password manager: a
restored database is unreadable in its encrypted fields without it.

## Restore

```
sh deploy/restore.sh backups/20261203T031500Z
```

It verifies the checksums, stops `web` and `jobs`, replaces the database (`pg_restore --clean`, in one
transaction) and the uploads, applies any newer migrations and starts again. Then open `/ready/` and sign in.

Practise it: restore the latest backup into a scratch stack once a month and write the date and how long it
took below. A backup that was never restored is a hope, not a backup.

| Date | Backup restored | Where | Took | By |
|---|---|---|---|---|
| 2026-12-03 | development database, 0.8 MB (`pg_dump -Fc` / `pg_restore --single-transaction`, the commands the scripts run) | scratch database on the development machine; row counts matched | 2 s | developer |
