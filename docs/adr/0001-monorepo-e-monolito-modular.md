# 0001. Monorepo com monólito modular em FastAPI

Status: Aceito · Data: 2026-11-28

## Contexto

O sistema tem cerca de 20 módulos, uma equipe de 1 a 2 pessoas, até 1.000 membros e uma VPS de 2 vCPU. O EVENTMER já usa FastAPI, SQLAlchemy 2 e Alembic, com um pacote por módulo (`router`, `service`, `schemas`, `models`).

## Decisão

- Um único repositório (`estabelecendooreino`) com `backend/` (FastAPI), `web/` (Next.js: painel, site público e PWA do membro) e, na Fase 2, `mobile/` (Expo).
- Backend como monólito modular: um processo de API, um banco e um pacote por módulo em `backend/app/modules/<modulo>/`.
- Módulos só conversam pelo `service` público do outro módulo, nunca importando `models` alheios. A exceção é o núcleo compartilhado (`people`, `identity`, `church`): todos podem referenciar suas tabelas por chave estrangeira e usar seus `models` em consultas de leitura.
- Tarefas assíncronas em Celery com Redis: um worker e um `beat` para agendamentos.
- Tipos TypeScript do frontend gerados a partir do OpenAPI do FastAPI.

## Consequências

- Deploy, testes e migrations ficam num lugar só, e uma mudança que cruza API e tela sai num único PR.
- Microserviços ficam descartados. Se um módulo um dia precisar sair, a fronteira por `service` facilita a extração.
- Um teste de arquitetura no CI (`tests/test_architecture.py`) impede um módulo de importar `models` de outro fora do núcleo.
