#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ceylongate}"
AWS_REGION="${AWS_REGION:-ap-southeast-2}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
export IMAGE_TAG

cd "$APP_DIR"

umask 077
aws ssm get-parameter \
  --region "$AWS_REGION" \
  --name "/ceylongate/prod/gov-env" \
  --with-decryption \
  --query "Parameter.Value" \
  --output text > .env.tmp
mv .env.tmp .env
chmod 600 .env

aws ssm get-parameter \
  --region "$AWS_REGION" \
  --name "/ceylongate/prod/hotel-env" \
  --with-decryption \
  --query "Parameter.Value" \
  --output text > .env.hotel.tmp
mv .env.hotel.tmp .env.hotel
chmod 600 .env.hotel

ECR_REGISTRY="$(grep -E '^ECR_REGISTRY=' .env | head -n1 | cut -d= -f2-)"
if [ -z "$ECR_REGISTRY" ]; then
  echo "ECR_REGISTRY is missing from .env" >&2
  exit 1
fi
export ECR_REGISTRY

aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$ECR_REGISTRY"

docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d --remove-orphans
docker compose -f docker-compose.prod.yml restart caddy

for svc in sandboxes:8010 gateway:8000 sovereign-agent:8020 gov-portal-api:8030; do
  name="${svc%%:*}"
  port="${svc##*:}"
  docker compose -f docker-compose.prod.yml exec -T "$name" \
    python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${port}/readyz', timeout=5)"
done

docker compose -f docker-compose.prod.yml exec -T hotel-agent \
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/healthz', timeout=5)"

docker image prune -f >/dev/null 2>&1 || true
echo "Deployment verified successfully for tag ${IMAGE_TAG}."
