# 0002. PostgreSQL 16 como banco único

Status: Aceito · Data: 2026-11-28

## Contexto

O EVENTMER roda em MySQL 8 (Aiven, plano gratuito com 1 GB). O sistema novo precisa de JSON indexável (campos customizáveis), índices parciais, busca sem acento, Row-Level Security como segunda barreira para dados pastorais e cálculo de distância simples. O prompt fixa PostgreSQL 16 na VPS.

## Decisão

- PostgreSQL 16 em container na VPS, um banco por ambiente (`mer_prod`, `mer_hml`).
- Chaves primárias `BIGINT` internas e `public_id` UUID exposto na API, o mesmo padrão do EVENTMER.
- Datas em `timestamptz` (UTC no banco, `America/Sao_Paulo` na interface). O EVENTMER usa `DateTime` sem fuso, e a migração converte os valores.
- Enums guardados como texto (`native_enum=False`), como no EVENTMER, para migrations simples.
- Extensões: `unaccent` e `pg_trgm` para busca de pessoas, `citext` para e-mail. PostGIS só se a distância por fórmula de Haversine não bastar.
- Campos customizáveis em `jsonb` com índice GIN.

## Consequências

- O EVENTMER precisa de um script de migração MySQL para PostgreSQL, testado em homologação ([análise](../fase-0/08-analise-eventmer.md#5-migração-do-banco)).
- O índice parcial resolve o "check-in único" que o EVENTMER faz com `UPDATE ... WHERE status='valid'`.
- O PostgreSQL 16 tem suporte da comunidade até novembro de 2028. A troca de versão maior entra no plano de manutenção de 2028.
