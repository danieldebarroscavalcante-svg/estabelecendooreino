#!/bin/sh
# Backup diário: pg_dump (formato custom, já comprimido) -> age (chave pública) -> R2.
# Retenção de 30 dias: regra de ciclo de vida do bucket no R2 (ver docs/operacao/implantacao.md).
set -eu
: "${ENV_NAME:?}" "${BACKUP_AGE_RECIPIENT:?}" "${R2_BUCKET:?}" "${R2_ENDPOINT:?}" "${R2_ACCESS_KEY_ID:?}" "${R2_SECRET_ACCESS_KEY:?}"

stamp=$(date -u +%Y%m%dT%H%M%SZ)
file="/tmp/mer-${ENV_NAME}-${stamp}.dump.age"
pg_dump --format=custom --no-owner --no-privileges | age --recipient "$BACKUP_AGE_RECIPIENT" > "$file"

rclone copyto "$file" ":s3:${R2_BUCKET}/${ENV_NAME}/$(basename "$file")" \
  --s3-provider Cloudflare --s3-endpoint "$R2_ENDPOINT" \
  --s3-access-key-id "$R2_ACCESS_KEY_ID" --s3-secret-access-key "$R2_SECRET_ACCESS_KEY" \
  --s3-no-check-bucket
size=$(wc -c < "$file")
rm -f "$file"
echo "backup ${ENV_NAME} ${stamp} enviado (${size} bytes)"
