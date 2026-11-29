# pg_dump do PostgreSQL 16, criptografia com age e envio ao Cloudflare R2 com rclone.
FROM postgres:16-alpine
RUN apk add --no-cache age rclone
COPY backup.sh restore.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/backup.sh /usr/local/bin/restore.sh
USER postgres
ENTRYPOINT []
CMD ["backup.sh"]
