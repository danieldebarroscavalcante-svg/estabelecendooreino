# 0007. EVENTMER copiado e adaptado como módulo de Eventos

Status: Aceito (pergunta 29) · Data: 2026-11-28

## Contexto

O EVENTMER (`cantemos`) funciona em produção e tem testes. O sistema do MER é o projeto principal e define os padrões; o EVENTMER entra como módulo. O EVENTMER tem cadastro próprio de usuários, equipe por evento e papéis por organização, que precisam se fundir ao cadastro único de pessoas e ao RBAC do sistema.

## Decisão

- O código do EVENTMER é copiado (sem o histórico de git) para `backend/app/modules/events/` e, nas telas, para `web/`, com um registro no topo do módulo apontando o commit de origem (`cantemos@e1c5464`).
- O que muda na cópia:
  - `users` e `organization_members` do EVENTMER deixam de existir. Quem compra ou organiza vira `person` com `user_account`, e os papéis passam para o RBAC.
  - `event_members` vira atribuição de papel com escopo de evento.
  - Participantes de ingressos ganham `person_id` opcional, preenchido pela deduplicação.
  - E-mails passam pelo módulo de comunicação; imagens passam a ficar no R2.
- O que fica como está: regras de lotação sem overbooking, lista de espera, check-in idempotente, código da recepção e os testes, que são portados junto.
- Depois da troca, o `cantemos` é arquivado no GitHub, só para leitura.

## Consequências

- O histórico de commits do EVENTMER fica no repositório arquivado, não no novo.
- Os testes do EVENTMER rodam no CI novo a partir do primeiro dia do módulo. Um teste que quebra na adaptação é um sinal de regressão, não de teste obsoleto.
