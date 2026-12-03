#!/bin/sh
# Back up Doctor Motors: the database (pg_dump, custom format) and both upload volumes (car photos and
# private documents), into one dated folder. Run it daily from cron on the server, next to docker-compose.yml:
#   15 3 * * *  cd /srv/doctor-motors && sh deploy/backup.sh >> /var/log/doctor-motors-backup.log 2>&1
# Then copy BACKUP_DIR off the server (object storage / another machine): a backup on the same disk is lost
# with the disk. Restore procedure: deploy/restore.sh and docs/DEPLOYMENT.md.
set -eu

BACKUP_DIR="${BACKUP_DIR:-./backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$BACKUP_DIR/$STAMP"
mkdir -p "$TARGET"

echo "[$STAMP] database"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$TARGET/db.dump"

echo "[$STAMP] uploads"
docker compose run --rm --no-deps -T -v "$(cd "$TARGET" && pwd)":/backup web \
    tar -C /app -czf /backup/uploads.tar.gz media private_media

# A dump that pg_restore cannot list is not a backup: check it before trusting it.
docker compose exec -T db pg_restore --list < "$TARGET/db.dump" > /dev/null
( cd "$TARGET" && sha256sum db.dump uploads.tar.gz > SHA256SUMS )

echo "[$STAMP] removing backups older than $KEEP_DAYS days"
find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAYS" -exec rm -rf {} +
echo "[$STAMP] done: $TARGET"
