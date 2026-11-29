# 0005. Docker Compose, Caddy e GitHub Actions na VPS, sem Coolify

Status: Aceito (perguntas 18 e 28) · Data: 2026-11-28

## Contexto

Todo o stack precisa caber numa VPS Hostinger KVM 2 (2 vCPU, 8 GB de RAM) com folga, incluindo homologação. O Coolify adicionaria um painel, um proxy e um banco próprios ocupando memória, para um ganho pequeno com uma equipe de uma ou duas pessoas.

## Decisão

- Docker Compose com dois projetos na mesma VPS, `mer-prod` e `mer-hml`, cada um com API, worker, `beat`, web, PostgreSQL e Redis.
- Um Caddy compartilhado na frente, com HTTPS automático: `estabelecendooreino.com` para a produção (site, app e painel) e `hml.estabelecendooreino.com` para a homologação.
- Limites de memória por container (`mem_limit`). Orçamento:

| Serviço | Produção | Homologação |
|---|---|---|
| PostgreSQL | 1.536 MB | 512 MB |
| API (uvicorn, 2 workers em produção) | 512 MB | 256 MB |
| Worker e `beat` (Celery) | 512 MB | 256 MB |
| Web (Next.js) | 512 MB | 384 MB |
| Redis | 128 MB | 64 MB |
| **Subtotal** | **3.200 MB** | **1.472 MB** |

  Somando Caddy (64 MB) e sistema mais Docker (cerca de 700 MB), o total fica perto de 5,4 GB e sobram cerca de 2,6 GB de folga.
- Imagens construídas no GitHub Actions e publicadas no GitHub Container Registry. O deploy entra por SSH com usuário restrito, faz `docker compose pull && up -d` e roda as migrations antes de trocar a API.
- O push na `main` vai para homologação. A produção só recebe uma tag `v*` aprovada.
- O desenvolvimento roda local com `docker compose up`.

## Consequências

- Homologação e produção dividem CPU. Testes de carga na homologação só rodam fora do horário dos cultos.
- Sem painel gráfico de deploy: o histórico fica nas Actions e nas tags.
- Se a folga cair abaixo de 1 GB, a primeira medida é desligar a homologação quando não estiver em uso; a segunda é passar para a KVM 4.
