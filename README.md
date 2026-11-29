# Estabelecendo o Reino

Sistema de gestão e app do Ministério Estabelecendo o Reino (MER).

Status: Fase 0 aprovada em 29/11/2026. Fase 1 em andamento: marco M1 (fundação) entregue no código, aguardando aprovação e a implantação na VPS ([acompanhamento](docs/fase-1/README.md)).

| Pasta | Conteúdo |
|---|---|
| [`backend/`](backend/) | API em FastAPI, PostgreSQL 16, Celery e Redis |
| [`web/`](web/README.md) | Next.js 16: site, app do membro (PWA), painel da gestão e guia do design system em `/design` |
| [`infra/`](infra/) | Docker Compose de produção e homologação, Caddy, backup criptografado e deploy |
| [`docs/`](docs/) | [Fase 0](docs/fase-0/README.md), [ADRs](docs/adr/README.md), [Fase 1](docs/fase-1/README.md) e [operação](docs/operacao/implantacao.md) |
| [`design/marca/`](design/marca/README.md) | Logo e regras de uso |
| [`PROMPT.md`](PROMPT.md) | Escopo completo e regras de trabalho |

## Rodar localmente

Com Docker, tudo de uma vez, com pessoas fictícias:

```bash
docker compose up --build
```

Abra `http://localhost:3000` e entre com `pastor.demo@exemplo.com`. O código de acesso aparece em `docker compose logs -f worker`.

Para desenvolver com recarga automática, com PostgreSQL 16 e Redis locais:

```bash
cd backend && uv sync && cp .env.example .env && uv run alembic upgrade head && uv run python -m app.cli seed && uv run python -m app.cli seed-demo
```

```bash
cd backend && uv run uvicorn app.main:app --reload --port 8000
```

```bash
cd backend && uv run celery -A app.workers.celery_app worker --beat --loglevel=INFO
```

```bash
cd web && npm install && npm run dev
```

## Testes

```bash
cd backend && uv run pytest
```

```bash
cd web && npm run lint && npm run typecheck && npm test
```

O CI roda os dois a cada push, mais o ciclo completo das migrations e o build do web.
