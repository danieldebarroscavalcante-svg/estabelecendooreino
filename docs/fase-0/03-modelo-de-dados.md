# Fase 0 · 3. Modelo de dados

O modelo tem 120 tabelas em 12 domínios, todas presas a um cadastro único de pessoas (`person`). Os diagramas abaixo mostram um domínio de cada vez, com as relações e só os campos que definem o domínio; a lista completa, com a fase de cada tabela, está em [Todas as entidades](#todas-as-entidades).

## Convenções

- Toda tabela tem `id BIGINT` interno, `public_id UUID` exposto na API, `created_at` e `updated_at` em `timestamptz`, e `created_by` quando a ação parte de uma pessoa. Os diagramas omitem esses campos.
- **Sede única, sem bloquear filiais.** Não há `church_id` em toda tabela, porque não é um sistema para várias igrejas. O que acontece num lugar (culto, sala, patrimônio, centro de custo) aponta para `site`, que começa com um só registro, "Sede". Uma congregação futura é um novo `site`, sem migração.
- Situações de cadastro, funções de ministério e categorias financeiras são tabelas configuráveis, nunca enums no código.
- Campos com `_enc` são criptografados na aplicação ([ADR 0009](../adr/0009-dados-sensiveis.md)).
- Exclusão de pessoa a pedido do titular é anonimização: nome e contatos apagados, histórico agregado preservado.

## 1. Pessoas, acesso e LGPD

```mermaid
erDiagram
    PERSON ||--o| USER_ACCOUNT : "tem conta"
    USER_ACCOUNT ||--o{ AUTH_IDENTITY : "Google, Apple"
    USER_ACCOUNT ||--o{ ROLE_ASSIGNMENT : recebe
    ROLE ||--o{ ROLE_ASSIGNMENT : "atribuído com escopo"
    ROLE ||--o{ ROLE_PERMISSION : contém
    PERMISSION ||--o{ ROLE_PERMISSION : ""
    PERSON }o--|| PERSON_STATUS : situação
    HOUSEHOLD ||--o{ HOUSEHOLD_MEMBER : reúne
    PERSON ||--o{ HOUSEHOLD_MEMBER : "pertence a"
    PERSON ||--o{ CONSENT : autoriza
    PERSON ||--o{ DATA_SUBJECT_REQUEST : solicita
    PERSON ||--o{ TIMELINE_ENTRY : "linha do tempo"
    SITE ||--o{ PERSON : "frequenta"

    PERSON {
        string full_name
        date birth_date
        string cpf UK "opcional"
        citext email
        string phone
        string cep
        bigint status_id FK
        date baptism_date
        date membership_date
        jsonb custom_fields
        timestamptz anonymized_at
    }
    USER_ACCOUNT {
        bigint person_id FK, UK
        bool totp_enabled
        string totp_secret_enc
        timestamptz last_login_at
    }
    ROLE_ASSIGNMENT {
        bigint account_id FK
        bigint role_id FK
        string scope_type "church, network, cell, ministry, event"
        bigint scope_id
        date ends_at
    }
    HOUSEHOLD_MEMBER {
        bigint household_id FK
        bigint person_id FK
        string relation "responsável, cônjuge, filho"
    }
    CONSENT {
        bigint person_id FK
        string purpose
        string legal_basis
        bigint given_by_person_id "responsável, se menor"
        timestamptz granted_at
        timestamptz revoked_at
    }
    TIMELINE_ENTRY {
        bigint person_id FK
        string kind
        string ref_type
        bigint ref_id
        string sensitivity "geral ou pastoral"
        timestamptz occurred_at
    }
```

Fora do diagrama: `church` (registro único com CNPJ, encarregado e configurações), `household` (a família, com nome), `custom_field_definition` (campos adicionais da ficha; os valores ficam em `person.custom_fields`), `login_code`, `refresh_token` (do EVENTMER), `audit_log` (só inserção) e `file` (metadados dos arquivos no R2).

## 2. Jornada, cuidado pastoral, oração e aconselhamento

```mermaid
erDiagram
    JOURNEY_TRACK ||--o{ JOURNEY_STEP : "etapas"
    JOURNEY_TRACK ||--o{ JOURNEY_ENROLLMENT : ""
    PERSON ||--o{ JOURNEY_ENROLLMENT : "percorre"
    JOURNEY_ENROLLMENT ||--o{ JOURNEY_STEP_PROGRESS : ""
    JOURNEY_ENROLLMENT ||--o{ FOLLOW_UP_TASK : "consolidação"
    PERSON ||--o{ FOLLOW_UP_TASK : "consolidador"
    PERSON ||--o{ PASTORAL_CONTACT : "recebe visita, ligação"
    PERSON ||--o{ ABSENCE_ALERT : "afastado"
    PERSON ||--o{ PRAYER_REQUEST : pede
    PRAYER_REQUEST ||--o{ PRAYER_REACTION : "orei por você"
    PRAYER_REQUEST ||--o| TESTIMONY : "virou testemunho"
    PERSON ||--o{ COUNSELING_REQUEST : solicita
    COUNSELING_REQUEST ||--o{ COUNSELING_SESSION : ""
    PERSON ||--o{ PASTOR_AVAILABILITY : "agenda do pastor"

    JOURNEY_STEP {
        bigint track_id FK
        int position
        string name
        int sla_hours "prazo da etapa"
    }
    FOLLOW_UP_TASK {
        bigint enrollment_id FK
        bigint assignee_person_id FK
        timestamptz due_at "48 h"
        int escalation_level "0 consolidador, 1 líder, 2 pastor"
        timestamptz done_at
        string outcome
    }
    ABSENCE_ALERT {
        bigint person_id FK
        int weeks_absent "padrão 3"
        bigint assigned_to FK
        string status
    }
    PRAYER_REQUEST {
        bigint author_person_id FK
        string visibility "mural, intercessores, pastores"
        bool is_anonymous
        text body_enc "fora do mural"
        timestamptz answered_at
    }
    COUNSELING_SESSION {
        bigint request_id FK
        bigint pastor_person_id FK
        timestamptz starts_at
        text notes_enc
    }
```

Um pedido anônimo guarda o autor para moderação, mas nenhuma tela mostra quem é. `PASTORAL_CONTACT`, `COUNSELING_*` e pedidos fora do mural têm Row-Level Security.

## 3. Células e ministérios

```mermaid
erDiagram
    CELL_NETWORK ||--o{ CELL_SUPERVISION : ""
    CELL_SUPERVISION ||--o{ CELL : ""
    CELL ||--o{ CELL : "multiplicou em"
    CELL ||--o{ CELL_MEMBERSHIP : ""
    PERSON ||--o{ CELL_MEMBERSHIP : participa
    CELL ||--o{ CELL_MEETING : "relatório semanal"
    CELL ||--o{ CELL_JOIN_REQUEST : "quero participar"
    MINISTRY ||--o{ MINISTRY : "departamentos"
    MINISTRY ||--o{ MINISTRY_FUNCTION : "funções"
    MINISTRY ||--o{ MINISTRY_MEMBERSHIP : ""
    PERSON ||--o{ MINISTRY_MEMBERSHIP : serve
    MINISTRY_FUNCTION ||--o{ MINISTRY_MEMBERSHIP : ""
    MINISTRY }o--o| COST_CENTER : "centro de custo"

    CELL {
        bigint supervision_id FK
        string name
        bigint leader_person_id FK
        int meeting_weekday
        time meeting_time
        numeric lat "ponto aproximado, público"
        numeric lon
        string status "ativa, multiplicando, pausada"
        bigint parent_cell_id FK
    }
    CELL_MEETING {
        bigint cell_id FK
        date held_on
        int visitors_count
        numeric offering_amount
        timestamptz submitted_at
    }
    MINISTRY {
        string name
        string kind "ministério ou departamento"
        bigint leader_person_id FK
        bigint parent_id FK
    }
```

Na interface, as células se chamam **MER HOME**, com rótulo configurável ([dados iniciais](10-dados-iniciais.md#mer-home)). O ponto da célula no mapa público é aproximado (arredondado numa grade de cerca de 200 m, em `public_latitude` e `public_longitude`), para não expor o endereço do anfitrião ao visitante; o ponto exato fica só para quem participa e para a gestão. O endereço exato só aparece depois que o líder aprova o pedido de participação.

## 4. Cultos, presença e escalas

```mermaid
erDiagram
    SITE ||--o{ SERVICE_TEMPLATE : "culto fixo"
    SERVICE_TEMPLATE ||--o{ SERVICE : "gera"
    SERVICE ||--o{ HEADCOUNT : "contagem de público"
    PERSON ||--o{ ATTENDANCE : presença
    SERVICE ||--o{ ATTENDANCE : ""
    CELL_MEETING ||--o{ ATTENDANCE : ""
    MINISTRY ||--o{ SCHEDULE_TEMPLATE : "modelo por culto"
    SERVICE ||--o{ SCHEDULE : ""
    SCHEDULE ||--o{ SCHEDULE_ASSIGNMENT : ""
    PERSON ||--o{ SCHEDULE_ASSIGNMENT : escalado
    SCHEDULE_ASSIGNMENT ||--o{ SWAP_REQUEST : "pede troca"
    PERSON ||--o{ AVAILABILITY_BLOCK : indisponível

    SITE {
        string name "Sede"
        numeric lat
        numeric lon
        int checkin_radius_m "80"
    }
    SERVICE {
        bigint template_id FK
        bigint site_id FK
        timestamptz starts_at
        timestamptz ends_at
        int checkin_opens_min "30"
        string youtube_video_id
    }
    ATTENDANCE {
        bigint person_id FK
        string context_type "service, cell_meeting, course_lesson, event_session"
        bigint context_id
        string source "qr, toque, automático, manual"
        bigint recorded_by FK
        timestamptz voided_at "correção do líder"
    }
    SCHEDULE_ASSIGNMENT {
        bigint schedule_id FK
        bigint person_id FK
        bigint function_id FK
        string status "pendente, confirmado, recusado, troca"
    }
```

`ATTENDANCE` é polimórfica (contexto + id) e tem chave única por pessoa e contexto, o que impede presença duplicada vinda de fontes diferentes. A detecção de conflito de escala cruza `SCHEDULE_ASSIGNMENT` da mesma pessoa no mesmo horário em ministérios diferentes, mais `AVAILABILITY_BLOCK`.

Na implementação (M4), as vagas por função ficaram num campo JSON `needs` ({função: quantidade}) em `SCHEDULE_TEMPLATE` e em `SCHEDULE`, no lugar da tabela `SCHEDULE_SLOT`: a lista é pequena e sempre lida inteira. Quem recusou ou trocou continua em `SCHEDULE_ASSIGNMENT` como histórico; a unicidade (escala, pessoa, função) vale só para quem está aguardando ou confirmado.

## 5. Kids

```mermaid
erDiagram
    PERSON ||--o| CHILD_PROFILE : "é criança"
    PERSON ||--o{ AUTHORIZED_GUARDIAN : "pode retirar"
    SITE ||--o{ KIDS_ROOM : ""
    KIDS_ROOM ||--o{ KIDS_CHECKIN : ""
    SERVICE ||--o{ KIDS_CHECKIN : ""
    PERSON ||--o{ KIDS_PRECHECKIN : "pré-check-in"
    KIDS_CHECKIN ||--o{ GUARDIAN_CALL : "chamar responsável"

    CHILD_PROFILE {
        bigint person_id FK
        text allergies_enc
        text medical_notes_enc
        text restrictions_enc
    }
    AUTHORIZED_GUARDIAN {
        bigint child_person_id FK
        bigint guardian_person_id FK
        string relation
        bool can_pickup
    }
    KIDS_CHECKIN {
        bigint child_person_id FK
        bigint room_id FK
        bigint service_id FK
        string pickup_code_hash
        timestamptz checked_out_at
        bigint picked_up_by FK
    }
    KIDS_ROOM {
        string name
        int min_age_months
        int max_age_months
        int capacity
    }
```

A etiqueta mostra nome, sala e um ícone de alerta quando há restrição de saúde, nunca o texto da restrição. O código de retirada é guardado só como hash.

## 6. Eventos (EVENTMER incorporado)

```mermaid
erDiagram
    EVENT ||--o{ EVENT_SESSION : ""
    EVENT_SESSION ||--o{ TICKET_TYPE : "tipos e lotes"
    EVENT ||--o{ EVENT_ORDER : ""
    PERSON ||--o{ EVENT_ORDER : "compra ou inscreve"
    EVENT_ORDER ||--o{ TICKET : ""
    TICKET_TYPE ||--o{ TICKET : ""
    PERSON |o--o{ TICKET : "participante deduplicado"
    TICKET ||--o{ EVENT_CHECKIN : ""
    EVENT_SESSION ||--o{ WAITLIST_ENTRY : ""
    EVENT ||--o{ COUPON : ""
    EVENT ||--o{ FORM_FIELD : "formulário"
    TICKET ||--o{ FORM_ANSWER : ""
    EVENT_ORDER |o--o| PAYMENT_INTENT : "se pago"
    MINISTRY |o--o{ EVENT : organiza

    EVENT {
        string slug UK "mantém /e/slug"
        string title
        string status
        int max_tickets_per_order
        string checkin_code "código da recepção"
        bigint ministry_id FK
    }
    EVENT_SESSION {
        timestamptz starts_at
        int capacity
        int overbooking_percent
        int reserved_count "trava sem overbooking"
    }
    TICKET {
        bigint order_id FK
        bigint person_id FK "nulo até deduplicar"
        string attendee_name
        string age_group
        string qr_token UK
        string status
    }
    EVENT_ORDER {
        string code UK "CNT-7K3P9"
        bigint buyer_person_id FK
        string status
        numeric total
    }
```

Do EVENTMER, `orders` vira `event_order` e `checkins` vira `event_checkin`, para não colidir com nomes genéricos. O que some: `users` e `organization_members`, absorvidos por `person`, `user_account` e `role_assignment`; `event_members`, que vira atribuição de papel com escopo de evento; e `assets`, que passa a ser `file` no R2. Detalhes em [`08-analise-eventmer.md`](08-analise-eventmer.md).

## 7. Contribuições, pagamentos e campanhas

```mermaid
erDiagram
    PERSON |o--o{ DONATION : contribui
    GIVING_FUND ||--o{ DONATION : "dízimo, oferta, missões"
    DONATION |o--o| PAYMENT_INTENT : ""
    PERSON ||--o{ RECURRING_GIVING : "Pix Automático"
    GIVING_FUND ||--o{ RECURRING_GIVING : ""
    RECURRING_GIVING ||--o{ PAYMENT_INTENT : "cobranças"
    CAMPAIGN ||--|| GIVING_FUND : "usa"
    PAYMENT_INTENT ||--o{ WEBHOOK_EVENT : "confirmações"
    DONATION |o--o| FINANCIAL_ENTRY : "lançamento"

    PAYMENT_INTENT {
        string provider "mercadopago, pagbank, itau"
        string provider_ref UK
        string method "pix, cartão, pix_automático"
        numeric amount
        string status
        string purpose_type "doação, evento"
        timestamptz paid_at
    }
    DONATION {
        bigint person_id FK "nulo = anônima"
        bigint fund_id FK
        numeric amount
        string source "app, manual, célula"
        string receipt_number UK
    }
    RECURRING_GIVING {
        bigint person_id FK
        numeric amount
        int day_of_month
        string provider_authorization_id
        string status
    }
    CAMPAIGN {
        string name
        numeric goal_amount
        date ends_on
        bool public_thermometer
    }
```

`WEBHOOK_EVENT` tem chave única por provedor e id do evento, o que torna o processamento idempotente.

## 8. Financeiro

```mermaid
erDiagram
    CHART_ACCOUNT ||--o{ CHART_ACCOUNT : "plano em árvore"
    CHART_ACCOUNT ||--o{ FINANCIAL_ENTRY : ""
    COST_CENTER ||--o{ FINANCIAL_ENTRY : ""
    BANK_ACCOUNT ||--o{ FINANCIAL_ENTRY : ""
    COUNTERPARTY |o--o{ FINANCIAL_ENTRY : "fornecedor"
    FINANCIAL_ENTRY ||--o{ EXPENSE_APPROVAL : ""
    APPROVAL_RULE ||--o{ EXPENSE_APPROVAL : "alçada"
    FINANCIAL_ENTRY ||--o{ ENTRY_ATTACHMENT : "comprovante"
    BANK_ACCOUNT ||--o{ BANK_STATEMENT_LINE : "extrato OFX"
    BANK_STATEMENT_LINE |o--o| FINANCIAL_ENTRY : "conciliado com"
    COST_CENTER ||--o{ BUDGET_LINE : "orçamento"
    FISCAL_PERIOD ||--o{ FINANCIAL_ENTRY : "mês fechado"

    FINANCIAL_ENTRY {
        string kind "receita, despesa, transferência"
        numeric amount
        date competence_date
        date due_date
        timestamptz paid_at
        string status "previsto, aguardando aprovação, aprovado, pago"
    }
    APPROVAL_RULE {
        numeric min_amount
        numeric max_amount
        bigint approver_role_id FK "hoje: pastor presidente"
    }
    BANK_STATEMENT_LINE {
        string fitid UK
        date posted_on
        numeric amount
    }
    FISCAL_PERIOD {
        int year
        int month
        timestamptz closed_at
    }
```

Uma despesa a partir de R$ 100 sem `ENTRY_ATTACHMENT` não passa para "aguardando aprovação". Mês fechado não aceita edição; correção vira lançamento de estorno no mês aberto. DRE, fluxo de caixa e o relatório para a assembleia são consultas sobre `FINANCIAL_ENTRY`, sem tabela própria.

## 9. Patrimônio, reservas e secretaria

```mermaid
erDiagram
    SITE ||--o{ SPACE : "salas"
    ASSET_ITEM ||--o{ ASSET_MAINTENANCE : ""
    ASSET_ITEM ||--o{ ASSET_LOAN : "empréstimo"
    PERSON ||--o{ ASSET_LOAN : ""
    SPACE |o--o| RESOURCE : "reservável"
    ASSET_ITEM |o--o| RESOURCE : "veículo, equipamento"
    RESOURCE ||--o{ RESERVATION : ""
    PERSON ||--o{ RESERVATION : solicita
    DOCUMENT_TEMPLATE ||--o{ DOCUMENT : "gera"
    PERSON |o--o{ DOCUMENT : "carta, declaração"
    PERSON ||--o{ MEMBER_CARD : "carteirinha"

    ASSET_ITEM {
        string tag_code UK "etiqueta QR"
        string name
        bigint responsible_person_id FK
        numeric acquisition_value
        string status
    }
    RESERVATION {
        bigint resource_id FK
        tstzrange period "sem sobreposição"
        string status
        bigint approved_by FK
    }
    DOCUMENT {
        string kind "ata, contrato, carta, declaração"
        string number UK
        bigint file_id FK
        date expires_on "alerta de vencimento"
    }
    MEMBER_CARD {
        bigint person_id FK
        string qr_token UK
        date expires_on
        timestamptz revoked_at
    }
```

Reservas usam uma restrição `EXCLUDE` do PostgreSQL sobre o período, então o banco recusa duas reservas sobrepostas do mesmo recurso.

## 10. Comunicação

```mermaid
erDiagram
    AUDIENCE ||--o{ ANNOUNCEMENT : "para quem"
    AUDIENCE ||--o{ OUTBOUND_MESSAGE : ""
    MESSAGE_TEMPLATE ||--o{ OUTBOUND_MESSAGE : ""
    OUTBOUND_MESSAGE ||--o{ DELIVERY : "por pessoa"
    PERSON ||--o{ DELIVERY : ""
    PERSON ||--o{ NOTIFICATION : "central"
    USER_ACCOUNT ||--o{ PUSH_SUBSCRIPTION : "aparelhos"
    PERSON ||--o{ COMM_PREFERENCE : "opt-out"

    AUDIENCE {
        string name
        jsonb rules "ministérios, células, idade, situação"
    }
    OUTBOUND_MESSAGE {
        string channel "push, email, whatsapp"
        timestamptz scheduled_at
        string status
    }
    DELIVERY {
        string status "enviado, entregue, falhou, devolvido"
        string provider_ref
        timestamptz opened_at
    }
```

O segmento (`AUDIENCE`) guarda regras, não a lista de pessoas: quem recebe é calculado na hora do envio. Aniversariantes são um segmento com regra de data.

## 11. Conteúdo, Bíblia e cursos

```mermaid
erDiagram
    SERMON_SERIES ||--o{ SERMON : ""
    SERMON ||--o{ SERMON_NOTE : "anotação pessoal"
    PERSON ||--o{ SERMON_NOTE : ""
    READING_PLAN ||--o{ READING_PLAN_DAY : ""
    READING_PLAN ||--o{ READING_ENROLLMENT : ""
    PERSON ||--o{ READING_ENROLLMENT : ""
    READING_ENROLLMENT ||--o{ READING_PROGRESS : "sequência"
    COURSE ||--o{ COURSE_CLASS : turmas
    COURSE_CLASS ||--o{ COURSE_LESSON : aulas
    COURSE_CLASS ||--o{ COURSE_ENROLLMENT : ""
    PERSON ||--o{ COURSE_ENROLLMENT : ""
    COURSE_CLASS ||--o{ ASSESSMENT : avaliações
    ASSESSMENT ||--o{ ASSESSMENT_GRADE : ""
    COURSE_LESSON ||--o{ ATTENDANCE : "presença"

    SERMON {
        string title
        bigint preacher_person_id FK
        date preached_on
        string youtube_video_id
        bigint audio_file_id FK
        bigint outline_file_id FK
        string bible_refs
    }
    SERMON_NOTE {
        bigint person_id FK "só o dono vê"
        bigint sermon_id FK
        text body
    }
    READING_ENROLLMENT {
        int current_streak
        date last_read_on
    }
    COURSE_ENROLLMENT {
        string status
        numeric final_grade
        bigint certificate_file_id FK
    }
```

Fora do diagrama: `devotional`, `news_post`, `public_page` (páginas do site em blocos `jsonb`) e `bible_version` (versões e licença; o texto só entra em `bible_verse` com licença, ver [pesquisa](09-pesquisas.md#bíblia-naa-e-nvi)).

## 12. Painel de saúde

O painel não tem tabelas próprias. São visões materializadas, atualizadas toda noite pelo worker: `mv_weekly_attendance`, `mv_visitor_retention`, `mv_journey_conversion`, `mv_cells_by_status`, `mv_ministry_engagement` e `mv_giving_vs_budget`. As tendências comparam as últimas 4 e 12 semanas.

## Todas as entidades

| Domínio | Tabelas | Fase |
|---|---|---|
| Igreja e locais | `church`, `site`, `space` | 1 (`space` na 2) |
| Pessoas | `person`, `person_status`, `household`, `household_member`, `custom_field_definition`, `timeline_entry` | 1 |
| Acesso | `user_account`, `auth_identity`, `login_code`, `refresh_token`, `role`, `permission`, `role_permission`, `role_assignment` | 1 |
| LGPD e auditoria | `consent`, `data_subject_request`, `audit_log`, `file`, `outbox` | 1 |
| Jornada | `journey_track`, `journey_step`, `journey_enrollment`, `journey_step_progress`, `follow_up_task` | 1 |
| Cuidado pastoral | `pastoral_contact`, `absence_alert` | 1 |
| Oração | `prayer_request`, `prayer_reaction`, `testimony` | 2 |
| Aconselhamento | `counseling_request`, `counseling_session`, `pastor_availability` | 2 |
| Células | `cell_network`, `cell_supervision`, `cell`, `cell_membership`, `cell_meeting`, `cell_join_request` | 1 |
| Ministérios | `ministry`, `ministry_function`, `ministry_membership` | 1 |
| Cultos e presença | `service_template`, `service`, `attendance`, `headcount` | 1 |
| Escalas | `schedule_template`, `schedule`, `schedule_assignment`, `swap_request`, `availability_block` | 1 |
| Kids | `child_profile`, `authorized_guardian`, `kids_room`, `kids_checkin`, `kids_precheckin`, `guardian_call` | 2 (`child_profile` na 1, pelo cadastro familiar) |
| Eventos | `event`, `event_session`, `ticket_type`, `event_order`, `ticket`, `event_checkin`, `waitlist_entry`, `event_message_template`, `event_broadcast`, `coupon`, `form_field`, `form_answer` | 1 (`coupon` e formulário na 2) |
| Contribuições | `giving_fund`, `donation`, `recurring_giving`, `payment_intent`, `webhook_event` | 1 (`recurring_giving` na 2) |
| Campanhas | `campaign` | 2 |
| Financeiro | `chart_account`, `cost_center`, `bank_account`, `counterparty`, `financial_entry`, `approval_rule`, `expense_approval`, `entry_attachment`, `bank_statement_line`, `budget_line`, `fiscal_period` | 2 (`giving_fund`, `cost_center` e `bank_account` já na 1) |
| Patrimônio e reservas | `asset_item`, `asset_maintenance`, `asset_loan`, `resource`, `reservation` | 2 |
| Secretaria | `document_template`, `document`, `member_card` | 2 (`member_card` na 1) |
| Comunicação | `audience`, `announcement`, `message_template`, `outbound_message`, `delivery`, `notification`, `push_subscription`, `comm_preference` | 1 |
| Conteúdo | `sermon_series`, `sermon`, `sermon_note`, `devotional`, `news_post`, `public_page` | 1 |
| Bíblia | `bible_version`, `bible_verse`, `reading_plan`, `reading_plan_day`, `reading_enrollment`, `reading_progress` | 1 (`bible_verse` só com licença) |
| Cursos e EBD | `course`, `course_class`, `course_lesson`, `course_enrollment`, `assessment`, `assessment_grade` | 2 |
