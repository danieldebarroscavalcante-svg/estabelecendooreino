# Fase 0 · 8. Análise do EVENTMER

O EVENTMER entra quase inteiro no sistema. Lotação sem overbooking, lista de espera, check-in idempotente, código da recepção, mensagens editáveis e os 101 testes são aproveitados. O que muda é o que o sistema já tem melhor: cadastro de pessoas, login, papéis, e-mail, arquivos e design system. A migração é um script de MySQL para PostgreSQL ensaiado em homologação, e os endereços antigos na Vercel viram redirecionamentos.

Base da análise: `cantemos@e1c5464`, lido em 28/11/2026 (README, `docs/01` a `07`, modelos, configuração e CI).

## 1. O que existe hoje

| Item | Situação |
|---|---|
| Backend | FastAPI 0.115, SQLAlchemy 2.0, Alembic, Pydantic 2, cerca de 5.300 linhas em `app/` e 12 módulos |
| Banco | MySQL 8 no Aiven gratuito (1 GB), 15 tabelas, 9 migrations, enums guardados como texto |
| Frontend | Next.js 14.2.35, React 18, Tailwind 3.4, tema só escuro, fonte Sora, laranja `#FF8A3D` |
| Hospedagem | Site em `cantemos-frontend.vercel.app`, API em `eventmer-api.onrender.com`, ambos gratuitos |
| E-mail | API do Gmail com refresh token OAuth, limite de cerca de 500 por dia |
| Testes e CI | 101 testes pytest; CI com ruff, pytest, migrations subindo e descendo no MySQL 8, e lint, typecheck e build do Next.js |
| Uso real | CANTEMOS 2026 em 19/11/2026: evento gratuito, 120 lugares, margem de 20%, cerca de 10 voluntários na recepção |

Funcionalidades prontas: página pública do evento, inscrição familiar com limite por pedido e cotas de prioridade, ingresso com QR por e-mail, "meus ingressos" por link, cancelamento total ou por pessoa, lista de espera com vaga guardada por 24 h, lembretes por botão no painel, check-in por câmera e por nome com vários operadores, código da recepção para voluntários sem conta, equipe com 4 níveis e convite, mensagens de e-mail editáveis com prévia, identidade visual por evento, teste geral e exportação CSV.

## 2. O que aproveitar, adaptar e descartar

| Peça | Decisão | Por quê |
|---|---|---|
| Regras de lotação (`reserved_count` com trava) | Aproveitar | Testada com 150 inscrições simultâneas |
| Lista de espera e lembretes | Aproveitar | Os lembretes passam do botão manual para agendamento no worker |
| Check-in (QR assinado, busca, idempotência por `client_uuid`) | Aproveitar | O modelo já está pronto para o check-in offline |
| Código da recepção | Aproveitar | Voluntário sem conta continua fazendo só check-in |
| Mensagens editáveis e layout de e-mail | Adaptar | Passam a usar o envio do módulo de comunicação |
| `users`, senha e `organization_members` | Substituir | Viram `person`, `user_account` e `role_assignment`; a equipe passa a entrar sem senha, com 2FA |
| `event_members` | Substituir | Vira atribuição de papel com escopo de evento |
| `assets` (imagens dentro do banco) | Substituir | Imagens vão para o R2 |
| Envio pela API do Gmail | Substituir | E-mail da Hostinger no domínio da igreja, com o SES como plano B ([ADR 0010](../adr/0010-email-transacional.md)) |
| `BackgroundTasks` dos envios em massa | Substituir | Fila no Celery, com novas tentativas |
| Repasse `/api/v1` dentro do Next.js | Descartar | O Caddy faz isso na VPS |
| Tema escuro, Sora e tokens próprios | Descartar | O design system do sistema vale para tudo ([prompt, seção 7](../../PROMPT.md)) |
| Multi-organização (Fase 5 do EVENTMER) | Descartar | Sede única; o `site` cobre filiais futuras |

## 3. Como o EVENTMER entra no sistema

| EVENTMER | Sistema |
|---|---|
| `organizations` | `church` (registro único) |
| `users` | `person` + `user_account`, unidos por e-mail |
| `organization_members.role` `owner` ou `admin` | Papel "Gestor de eventos" com escopo igreja |
| `organization_members.role` `manager` | Papel "Produção de eventos" com escopo igreja |
| `organization_members.role` `checkin` | Papel "Recepção" com escopo igreja |
| `event_members.role` (`admin`, `manager`, `checkin`) | Os mesmos três papéis, com escopo de evento |
| `events`, `event_sessions`, `ticket_types` | Mesmas tabelas, com `ministry_id` e `site_id` opcionais |
| `orders` | `event_order`, com `buyer_person_id` |
| `tickets` | `ticket`, com `person_id` preenchido pela deduplicação |
| `checkins` | `event_checkin` |
| `waitlist_entries`, `message_templates`, `broadcasts` | `waitlist_entry`, `event_message_template`, `event_broadcast` |
| `assets` | `file` no R2 |
| `refresh_tokens` | Descartados; todos entram de novo no primeiro acesso |

O inscrito em evento vira pessoa no cadastro: e-mail igual liga direto; telefone igual com nome parecido vai para uma fila de revisão da secretaria, sem fusão automática (história F1-28).

## 4. O que fica para depois

Itens que o EVENTMER planejava para as suas Fases 2 a 4 entram no backlog do sistema como parte do épico de eventos da Fase 2: check-in offline (o modelo já suporta), caravanas, pré-venda por código, formulário personalizado, confirmação de presença ("ainda vai?"), lotes e cupons, e pagamento de ingresso pela camada de pagamentos.

## 5. Migração do banco

Um script Python lê o MySQL com os modelos antigos e grava no PostgreSQL com os modelos novos. Uma cópia direta de tabelas (pgloader) não serve, porque a estrutura muda: `users` vira pessoa e conta, e imagens saem do banco.

1. **Esquema:** o Alembic do sistema cria as tabelas no PostgreSQL.
2. **Pessoas:** cada `users` vira `person` e `user_account`; o e-mail não se repete.
3. **Eventos:** eventos, sessões, tipos, pedidos, ingressos, check-ins, lista de espera, mensagens e envios são copiados preservando os `public_id`.
4. **Datas:** o EVENTMER grava UTC sem fuso (`utcnow`); o script converte para `timestamptz` em UTC.
5. **Imagens:** cada `assets.data` é enviado ao R2 e vira `file`; o evento passa a apontar para ele.
6. **Papéis:** `organization_members` e `event_members` viram `role_assignment`.
7. **Conferência:** contagem de registros por tabela, soma de `reserved_count` por sessão e check-ins por sessão, iguais na origem e no destino. Diferença para o script.
8. **Deduplicação:** depois da carga, o job da F1-28 liga ingressos a pessoas.

**Segredos para manter os links válidos.** O QR do ingresso é um HMAC do `public_id` com `QR_SECRET`, e o link de "meus ingressos" é um HMAC com o mesmo segredo. Preservar os `public_id` e copiar o `QR_SECRET` do Render para a VPS mantém válidos os QR e links já enviados. Como o único evento real já passou, perder esses links é aceitável, mas preservá-los custa só copiar uma variável.

O ensaio roda em homologação com uma cópia do banco de produção, que é apagada depois da conferência.

## 6. Troca de hospedagem e links públicos

```mermaid
flowchart LR
    A["Ensaio em homologação<br/>com cópia do banco"] --> B{"Conferência<br/>bateu?"}
    B -- não --> A
    B -- sim --> C["Dia da troca:<br/>painel do EVENTMER<br/>só leitura"]
    C --> D["Cópia final do MySQL<br/>e script de migração"]
    D --> E["Conferência final"]
    E --> F["Vercel passa a<br/>redirecionar para<br/>o novo domínio"]
    F --> G["30 dias de observação"]
    G --> H["Arquivar o cantemos,<br/>desligar Render e Aiven,<br/>cópia final no R2"]
```

| Endereço antigo | Destino |
|---|---|
| `cantemos-frontend.vercel.app/e/:slug` | `estabelecendooreino.com/e/:slug` |
| `cantemos-frontend.vercel.app/ingresso/:token` | `estabelecendooreino.com/ingresso/:token` |
| `cantemos-frontend.vercel.app/checkin/:slug` | `estabelecendooreino.com/recepcao/evento/:slug` |
| `cantemos-frontend.vercel.app/painel/*` | `estabelecendooreino.com/painel/eventos` |
| `cantemos-frontend.vercel.app/` e demais | `estabelecendooreino.com/` |
| `eventmer-api.onrender.com` | Desligada; só o site antigo a usava |

Os redirecionamentos ficam no `vercel.json` de um projeto mínimo na Vercel, que continua gratuito. A troca só acontece sem evento com inscrição aberta. Há um evento em 19/12/2026, então o EVENTMER segue na hospedagem atual até lá; como o módulo de Eventos é o marco M5 da Fase 1, a troca já cairia depois dessa data.

## 7. Riscos

| Risco | Mitigação |
|---|---|
| Fusão errada de pessoas na deduplicação | Só e-mail igual liga direto; o resto vai para revisão manual |
| QR e links antigos param de funcionar | Preservar `public_id` e `QR_SECRET` |
| Diferença de fuso nas datas | Conversão explícita de UTC sem fuso, com teste comparando horários de sessões |
| Imagem perdida na passagem para o R2 | Conferência de hash de cada arquivo antes de apagar o Aiven |
| Equipe do EVENTMER perde o acesso | Quem tinha conta recebe convite para o primeiro login no sistema, com o mesmo e-mail |
| Comportamento diferente após a adaptação | Os 101 testes portados rodam no CI desde o primeiro commit do módulo |
