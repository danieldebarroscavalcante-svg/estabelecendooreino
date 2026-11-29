#!/bin/sh
# Chamado pelo GitHub Actions na VPS:  deploy.sh <prod|hml> <tag-da-imagem>
set -eu
env_name="$1"
tag="$2"
dir="/srv/mer/${env_name}"
cd "$dir"
cp /srv/mer/infra/compose.yml compose.yml
sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=${tag}/" .env
docker compose -p "mer-${env_name}" pull --quiet
docker compose -p "mer-${env_name}" up -d --remove-orphans --wait
docker image prune -f >/dev/null
# Caddyfile may have changed with this deploy; reloading is a no-op when it did not.
docker compose -p mer-proxy -f /srv/mer/infra/caddy/compose.yml exec -T caddy caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || true
echo "mer-${env_name} em ${tag}"
