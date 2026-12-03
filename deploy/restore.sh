#!/bin/sh
# Restore Doctor Motors from one backup folder made by deploy/backup.sh:
#   sh deploy/restore.sh backups/20261203T031500Z
# It REPLACES the current database and uploads. The web and jobs services are stopped while it runs.
set -eu

SOURCE="${1:?give the backup folder, e.g. backups/20261203T031500Z}"
[ -f "$SOURCE/db.dump" ] && [ -f "$SOURCE/uploads.tar.gz" ] || { echo "not a backup folder: $SOURCE" >&2; exit 1; }
( cd "$SOURCE" && sha256sum -c SHA256SUMS )

echo "stopping web and jobs"
docker compose stop web jobs

echo "database"
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' \
    < "$SOURCE/db.dump"

echo "uploads"
docker compose run --rm --no-deps -T -v "$(cd "$SOURCE" && pwd)":/backup web \
    sh -c 'rm -rf /app/media/* /app/private_media/* && tar -C /app -xzf /backup/uploads.tar.gz'

echo "applying migrations newer than the backup, then starting again"
docker compose run --rm release
docker compose up -d web jobs
echo "restored from $SOURCE - open /ready/ and sign in once to check"
