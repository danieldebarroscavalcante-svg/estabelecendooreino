# Registro de decisões (ADR)

Cada decisão técnica relevante vira um arquivo curto: contexto, decisão e consequências. Uma decisão nunca é apagada. Se mudar, um novo ADR a substitui e o antigo passa a "Substituído por".

| # | Decisão | Status |
|---|---|---|
| [0001](0001-monorepo-e-monolito-modular.md) | Monorepo com monólito modular em FastAPI | Aceito |
| [0002](0002-postgresql.md) | PostgreSQL 16 como banco único | Aceito |
| [0003](0003-nextjs-versao-atual.md) | Next.js 16 no lugar do 14 | Aceito |
| [0004](0004-autenticacao.md) | Login sem senha, Google na Fase 1, Apple na Fase 2, 2FA na gestão | Aceito |
| [0005](0005-implantacao-na-vps.md) | Docker Compose, Caddy e GitHub Actions na VPS, sem Coolify | Aceito |
| [0006](0006-arquivos-no-r2.md) | Arquivos e backups no Cloudflare R2 | Aceito |
| [0007](0007-incorporacao-do-eventmer.md) | EVENTMER copiado e adaptado como módulo de Eventos | Aceito |
| [0008](0008-camada-de-pagamentos.md) | Camada de provedores de pagamento | Aceito |
| [0009](0009-dados-sensiveis.md) | Escopo obrigatório e criptografia de campo para dados sensíveis | Aceito |
| [0010](0010-email-transacional.md) | E-mail pela Hostinger, com o SES como plano B | Aceito |
| [0011](0011-pix-na-chave-cnpj.md) | Contribuições por Pix na chave CNPJ, sem intermediador | Aceito |
| [0012](0012-eventos-dentro-do-sistema.md) | EVENTMER dentro do sistema: níveis da equipe, QR e recepção | Aceito |

Modelo:

```markdown
# NNNN. Título

Status: Proposto | Aceito | Substituído por NNNN · Data: AAAA-MM-DD

## Contexto
## Decisão
## Consequências
```
