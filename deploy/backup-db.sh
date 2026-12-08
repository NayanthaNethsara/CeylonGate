#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ceylongate}"
AWS_REGION="${AWS_REGION:-ap-southeast-2}"
cd "$APP_DIR"

GOV_POSTGRES_USER="$(grep -E '^GOV_POSTGRES_USER=' .env | head -n1 | cut -d= -f2-)"
GOV_POSTGRES_DB="$(grep -E '^GOV_POSTGRES_DB=' .env | head -n1 | cut -d= -f2-)"
DEPLOY_BUCKET="$(grep -E '^DEPLOY_BUCKET=' .env | head -n1 | cut -d= -f2-)"

if [ -z "$GOV_POSTGRES_USER" ] || [ -z "$GOV_POSTGRES_DB" ] || [ -z "$DEPLOY_BUCKET" ]; then
  echo "Missing database or DEPLOY_BUCKET configuration in .env" >&2
  exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TMP_DUMP="/tmp/ceylongate-${STAMP}.dump"
trap 'rm -f "$TMP_DUMP"' EXIT

docker compose -f docker-compose.prod.yml exec -T postgres-gov \
  pg_dump -U "$GOV_POSTGRES_USER" -d "$GOV_POSTGRES_DB" -Fc > "$TMP_DUMP"

aws s3 cp "$TMP_DUMP" "s3://${DEPLOY_BUCKET}/backups/ceylongate-${STAMP}.dump" \
  --region "$AWS_REGION" \
  --sse AES256 \
  --only-show-errors

echo "Backup uploaded: backups/ceylongate-${STAMP}.dump"
