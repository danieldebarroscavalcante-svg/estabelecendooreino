# Fase 0 · 2. Arquitetura

O sistema roda inteiro numa VPS: um app Next.js para todas as telas, uma API FastAPI modular, um worker Celery, PostgreSQL e Redis, atrás de um Caddy com HTTPS. Os serviços externos são só os que a VPS não deve fazer sozinha: arquivos e backups (R2), e-mail (o da Hostinger que a igreja já tem, com o SES como plano B), push, pagamentos e login com Google. As decisões de cada peça estão nos [ADRs](../adr/README.md).

## Componentes

```mermaid
flowchart LR
    subgraph Pessoas
        V["Visitante<br/>site público"]
        M["Membro<br/>PWA · app nativo na Fase 2"]
        G["Gestão<br/>painel web"]
        R["Recepção e Kids<br/>celular ou tablet"]
    end

    subgraph VPS["VPS Hostinger KVM 2"]
        C["Caddy<br/>HTTPS"]
        W["web · Next.js 16<br/>site · app · painel · recepção"]
        A["API · FastAPI<br/>monólito modular"]
        K["worker + beat · Celery<br/>lembretes, alertas, envios"]
        P[("PostgreSQL 16")]
        Q[("Redis<br/>fila e cache")]
    end

    subgraph Externos
        PG["Mercado Pago · PagBank · Itaú<br/>pagamentos"]
        GO["Google<br/>login"]
        S3["Cloudflare R2<br/>arquivos e backups"]
        EM["E-mail Hostinger<br/>SES como plano B"]
        PU["FCM · Web Push · APNs<br/>push"]
        WA["WhatsApp Cloud API<br/>Fase 2"]
    end

    V & M & G & R --> C
    C -- "páginas" --> W
    C -- "/api/v1" --> A
    W -- "dados das páginas" --> A
    A --> P & Q
    K --> P & Q
    A --> PG & GO & S3
    PG -. "webhook" .-> C
    K --> EM & PU & WA
    K -- "backup diário" --> S3
```

Tudo fica num só domínio: o Caddy entrega `/api/v1/*` direto à API e o resto ao Next.js. O cookie de sessão vale para os dois, e não há CORS. O EVENTMER fazia esse repasse dentro do Next.js porque front e API ficavam em hospedagens diferentes; na VPS o Caddy faz isso sem custo. Sentry e o monitor de disponibilidade observam as três peças e ficam fora do diagrama.

| Peça | Papel | Observação |
|---|---|---|
| web | Site público (`/`), app do membro (`/app`, PWA), painel (`/painel`), recepção (`/recepcao`) e páginas públicas de eventos (`/e/[slug]`, mantidas do EVENTMER) | Um app só, com áreas separadas por rota e protegidas por papel |
| API | Regras de negócio, permissões, OpenAPI | Única fonte da verdade: lotação, escopo e check-in nunca são decididos só na tela |
| worker e beat | Envios, lembretes, alertas de afastamento e de consolidação, relatórios, conciliação | Lê a caixa de saída (`outbox`) do banco, nunca recebe chamada direta da tela |
| PostgreSQL | Dados de todos os módulos | Row-Level Security nas tabelas pastorais ([ADR 0009](../adr/0009-dados-sensiveis.md)) |
| Redis | Fila do Celery, limite de requisições, cache curto | Sem dado que não possa ser perdido |

## Módulos do backend

Um pacote por módulo em `backend/app/modules/`, cada um com `router`, `service`, `schemas` e `models` ([ADR 0001](../adr/0001-monorepo-e-monolito-modular.md)). O núcleo é usado por todos; os demais só conversam pelo `service` do outro módulo.

| Camada | Módulos | Fase |
|---|---|---|
| Núcleo | `identity` (contas, login, 2FA) · `access` (papéis e escopos) · `people` (pessoas, famílias, campos customizáveis, linha do tempo) · `church` (dados da igreja, locais, configurações) · `audit` · `privacy` (consentimentos e pedidos do titular) | 1 |
| Cuidado | `journey` (trilhas e consolidação) · `pastoral` (visitas, ligações, alerta de afastamento) · `prayer` · `counseling` | 1 · 1 · 2 · 2 |
| Comunidade | `cells` · `ministries` · `schedules` (escalas) · `attendance` (cultos, presença, check-in) · `kids` · `events` (EVENTMER) · `courses` (EBD) | 1, exceto `kids` e `courses` na 2 |
| Dinheiro | `giving` (contribuições) · `payments` (provedores) · `finance` · `campaigns` | 1 · 1 · 2 · 2 |
| Operação | `assets` (patrimônio) · `reservations` · `secretariat` (documentos) | 2 |
| Comunicação e conteúdo | `communication` (avisos, push, e-mail, WhatsApp) · `content` (mensagens, devocionais, notícias, planos de leitura, CMS) · `bible` | 1, com WhatsApp na 2 |
| Inteligência | `analytics` (painel de saúde) · `assistant` (IA) | 1 · 3 |

## Regras que atravessam todos os módulos

- **Escopo na camada de dados.** Toda consulta passa por uma sessão com o contexto do usuário, que aplica os filtros de igreja, ministério e célula ([ADR 0009](../adr/0009-dados-sensiveis.md)).
- **Caixa de saída.** Uma ação que dispara envio (inscrição, troca de escala, pagamento confirmado) grava o evento na tabela `outbox` na mesma transação. O worker publica depois, e nada se perde se o envio falhar.
- **Auditoria.** Alterações de cadastro, finanças e permissões, e toda leitura de dado pastoral ou de saúde, vão para `audit_log`. A tabela só aceita inserção: o usuário do banco da API não tem `UPDATE` nem `DELETE` nela.
- **Localização sem rastro.** A API recebe a coordenada, calcula a distância e descarta o valor. A coordenada nunca é gravada nem aparece em log (filtro no logger e no Sentry).
- **Observabilidade.** Sentry no front e no back, logs em JSON e `GET /api/v1/health` e `/health/db` vigiados pelo monitor.
- **Backups.** `pg_dump` diário criptografado (`age`) enviado ao R2, retenção de 30 dias e restauração testada todo mês em homologação, com registro em `docs/operacao/restauracoes.md`.

## Fluxo: check-in em um toque (Fase 1)

```mermaid
sequenceDiagram
    actor Mb as Membro
    participant App as PWA
    participant API
    participant DB as PostgreSQL
    Mb->>App: abre o app no templo
    App->>API: GET /attendance/checkin-window
    API-->>App: culto aberto agora? (janela de 30 min antes até o fim)
    App->>App: pede a localização ao navegador
    App->>API: POST /attendance/checkin {lat, lon, precisão}
    API->>API: distância até o templo ≤ 80 m e precisão aceitável?
    API->>DB: grava presença (origem "toque"), sem coordenadas
    API-->>App: presença registrada
```

O navegador não lê a localização com o app fechado, então não há como medir a permanência mínima de 15 minutos com um toque só.

**Proposta** (pergunta 33): na Fase 1, o toque vale dentro do raio e da janela, e a permanência mínima só se aplica ao check-in automático da Fase 2, que recebe os eventos de entrada e saída do perímetro. O líder continua podendo corrigir qualquer presença.

## Fluxo: contribuição por Pix (Fase 1)

```mermaid
sequenceDiagram
    actor Mb as Membro
    participant App as PWA
    participant API
    participant MP as Mercado Pago
    participant W as worker
    Mb->>App: dízimo de R$ 150
    App->>API: POST /giving/intents
    API->>MP: cria cobrança Pix (QR dinâmico)
    MP-->>API: QR e código copia e cola
    API-->>App: mostra QR e copia e cola
    Mb->>MP: paga no app do banco
    MP->>API: webhook (assinatura verificada)
    API->>API: confirma pela consulta ao provedor (idempotente)
    API->>W: outbox: contribuição confirmada
    W-->>Mb: push e e-mail com o comprovante
```

A contribuição só vira lançamento quando o provedor confirma. O valor exibido ao membro nunca é a prova de pagamento ([ADR 0008](../adr/0008-camada-de-pagamentos.md)).

Este fluxo vale se as contribuições passarem pelo Mercado Pago. A proposta da pergunta 35 troca os passos com o provedor por um QR gerado na própria chave CNPJ, e a confirmação passa a ser da tesouraria, pelo extrato, até a Fase 2 automatizar ([ADR 0011](../adr/0011-pix-na-chave-cnpj.md)).

## Implantação

Produção e homologação na mesma VPS, com o orçamento de memória do [ADR 0005](../adr/0005-implantacao-na-vps.md): perto de 5,4 GB usados e 2,6 GB de folga. O push na `main` vai para `hml.estabelecendooreino.com`, e uma tag `v*` aprovada vai para `estabelecendooreino.com`.

Mapas (células e raio do templo) usam MapLibre com mapa do OpenStreetMap. O líder marca o ponto da célula no mapa, sem serviço pago de geocodificação. O CEP é preenchido automaticamente por uma consulta pública (ViaCEP), com fallback para digitação.
