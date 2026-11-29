#!/bin/sh
# Teste de restauração (mensal) ou recuperação de desastre.
#   restore.sh <arquivo no R2, ex.: prod/mer-prod-20261201T061500Z.dump.age>
# Por padrão restaura num banco temporário, confere as contagens e apaga o banco:
# dados reais nunca ficam na homologação. Para recuperar de verdade, defina RESTORE_INTO=<banco>.
# A chave privada do age (guardada fora da VPS) entra montada em /run/secrets/age.key.
set -eu
: "${1:?informe o arquivo}" "${R2_BUCKET:?}" "${R2_ENDPOINT:?}" "${R2_ACCESS_KEY_ID:?}" "${R2_SECRET_ACCESS_KEY:?}"
key=${AGE_IDENTITY_FILE:-/run/secrets/age.key}
[ -r "$key" ] || { echo "chave privada do age não encontrada em $key"; exit 1; }

started=$(date +%s)
rclone copyto ":s3:${R2_BUCKET}/$1" /tmp/restore.dump.age \
  --s3-provider Cloudflare --s3-endpoint "$R2_ENDPOINT" \
  --s3-access-key-id "$R2_ACCESS_KEY_ID" --s3-secret-access-key "$R2_SECRET_ACCESS_KEY"
age --decrypt --identity "$key" /tmp/restore.dump.age > /tmp/restore.dump
rm -f /tmp/restore.dump.age

target=${RESTORE_INTO:-mer_restore_$(date -u +%Y%m%d%H%M%S)}
temporary=${RESTORE_INTO:+no}
if [ "${temporary:-yes}" = "yes" ]; then
  psql -q -c "create database \"$target\""
  psql -q -d "$target" -c "create extension if not exists citext; create extension if not exists unaccent; create extension if not exists pg_trgm;"
fi
pg_restore --clean --if-exists --no-owner --no-privileges --dbname "$target" /tmp/restore.dump
rm -f /tmp/restore.dump
psql -At -d "$target" -c "select 'pessoas: ' || count(*) from person" -c "select 'contas: ' || count(*) from user_account" -c "select 'auditoria: ' || count(*) from audit_log"
if [ "${temporary:-yes}" = "yes" ]; then
  psql -q -c "drop database \"$target\""
  echo "banco temporário $target apagado"
fi
echo "restauração de $1 concluída em $(( $(date +%s) - started )) s"
