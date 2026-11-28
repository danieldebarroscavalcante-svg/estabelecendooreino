# 0006. Arquivos e backups no Cloudflare R2

Status: Aceito (pergunta 20) · Data: 2026-11-28

## Contexto

O sistema guarda fotos de perfil, banners, áudios e esboços de mensagens, comprovantes financeiros, documentos da secretaria e fotos do patrimônio. O EVENTMER guarda imagens dentro do MySQL (tabela `assets`), porque a hospedagem gratuita apagava o disco a cada deploy. Os backups precisam ficar fora da VPS.

## Decisão

- Cloudflare R2, compatível com S3, com dois buckets: `mer-arquivos` (privado) e `mer-backups` (privado, com regra de expiração de 30 dias).
- Nada é público por padrão. Downloads saem por URL assinada de curta duração (5 min) gerada pela API depois da checagem de permissão. A exceção são banners e imagens do site público, servidos por um domínio de CDN.
- Comprovantes, documentos e anexos de aconselhamento são criptografados pela API antes do envio ([ADR 0009](0009-dados-sensiveis.md)).
- As imagens da tabela `assets` do EVENTMER migram para o R2 na troca.

## Consequências

- Exige uma conta na Cloudflare. O plano gratuito cobre 10 GB, e passar disso custa pouco ([custo](../fase-0/07-custo-mensal.md)).
- O MinIO fica descartado: ocuparia memória na VPS e não resolveria o backup fora dela.
