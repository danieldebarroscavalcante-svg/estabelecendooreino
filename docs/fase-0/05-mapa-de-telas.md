# Fase 0 · 5. Mapa de telas e fluxos

O produto tem quatro áreas num só app Next.js: o site público, o app do membro (PWA com tab bar de 5 abas), o painel da gestão (barra lateral com 9 grupos) e a recepção (telas de tablet para check-in). A seguir vêm o mapa de cada área e os 6 fluxos principais. O desenho visual de cada tela sai do design system, na Fase 1.

## Áreas e endereços

| Área | Endereço | Quem usa | Dispositivo principal |
|---|---|---|---|
| Site público | `/`, `/celulas`, `/mensagens`, `/e/[slug]` | Visitante | Celular |
| App do membro | `/app/...` (PWA instalável) | Membro, voluntário, líderes | Celular |
| Painel | `/painel/...` | Gestão | Computador; celular para líderes |
| Recepção | `/recepcao/...` | Voluntários de recepção e Kids | Tablet ou celular |

## App do membro

```mermaid
flowchart TB
    APP(["App do membro"])
    APP --> T1["Início"]
    APP --> T2["Agenda"]
    APP --> T3["Conteúdo"]
    APP --> T4["Contribuir"]
    APP --> T5["Eu"]

    T1 --> T1a["Fazer check-in<br/>aparece na janela do culto"]
    T1 --> T1b["Minha próxima escala"]
    T1 --> T1c["Avisos do ministério e da célula"]
    T1 --> T1d["Devocional do dia"]
    T1 --> T1e["Mural de oração<br/>Fase 2"]

    T2 --> T2a["Cultos"]
    T2 --> T2b["Eventos e meus ingressos"]
    T2 --> T2c["Minhas escalas<br/>confirmar · recusar · trocar"]
    T2 --> T2d["Cursos e EBD"]

    T3 --> T3a["Ao vivo"]
    T3 --> T3b["Mensagens e anotações"]
    T3 --> T3c["Bíblia e planos de leitura"]
    T3 --> T3d["Devocionais"]

    T4 --> T4a["Dízimo e oferta por Pix"]
    T4 --> T4b["Campanhas"]
    T4 --> T4c["Histórico e comprovantes"]

    T5 --> T5a["Perfil e família"]
    T5 --> T5b["Carteirinha"]
    T5 --> T5c["Meu MER HOME · ministérios"]
    T5 --> T5d["Meus pedidos de oração<br/>Fase 2"]
    T5 --> T5e["Kids: filhos e pré-check-in"]
    T5 --> T5f["Aconselhamento"]
    T5 --> T5g["Notificações · privacidade e dados"]
```

Para quem tem papel de liderança, a aba **Eu** mostra também a seção "Liderança", com atalhos para as tarefas que se faz pelo celular: relatório de célula, consolidações pendentes, alertas de afastamento e escalas do ministério.

O site público tem página inicial da igreja, horários dos cultos, mapa de células com pedido para participar, biblioteca de mensagens, páginas de eventos (os mesmos endereços `/e/[slug]` do EVENTMER) e o formulário "sou visitante", que leva à consolidação.

## Painel da gestão

| Grupo | Telas |
|---|---|
| Visão geral | Painel de saúde: membros ativos, frequência, retenção, conversão da jornada, células, engajamento, arrecadação versus orçamento |
| Pessoas | Lista e busca · ficha da pessoa com linha do tempo · famílias · importação de planilha · jornada e consolidação · cuidado pastoral · afastados |
| Comunidade | Células (mapa, hierarquia, relatórios) · ministérios · escalas · cultos e presença · Kids · cursos e EBD |
| Eventos | As telas do EVENTMER: configurações, identidade, mensagens, equipe, inscritos, números, lista, teste geral, recepção |
| Comunicação | Avisos · envios por push, e-mail e WhatsApp · segmentos · modelos · aniversariantes |
| Conteúdo | Mensagens e séries · devocionais · planos de leitura · notícias · páginas do site |
| Financeiro | Contribuições · lançamentos · contas a pagar e receber · aprovações · conciliação · orçamento · relatórios (fluxo de caixa, DRE, assembleia) · campanhas |
| Operação | Patrimônio · reservas · secretaria e documentos · carteirinhas |
| Configurações | Igreja e locais · cultos fixos · papéis e usuários · LGPD e consentimentos · auditoria · integrações |

Cada pessoa vê só os grupos e telas que seus papéis liberam ([matriz](04-matriz-de-permissoes.md)).

## Recepção

| Tela | Para quê |
|---|---|
| Leitura de QR | Presença no culto, ingresso de evento e carteirinha, com resultado verde, âmbar ou vermelho como no EVENTMER |
| Busca por nome | Plano B sem QR |
| Contagem de público | Contador de adultos e crianças por culto |
| Kids: entrada | Pré-check-ins do dia, impressão de etiqueta, alerta de saúde |
| Kids: saída | Código de retirada e conferência do responsável autorizado |

## Fluxo 1. Visitante até a consolidação

```mermaid
flowchart LR
    A["Visitante preenche<br/>'sou visitante'<br/>(site ou QR no culto)"] --> B["Pessoa criada<br/>situação: visitante"]
    B --> C["Entra na trilha<br/>Visitante"]
    C --> D["Tarefa de primeiro contato<br/>para o consolidador · 48 h"]
    D --> E{"Contato feito<br/>no prazo?"}
    E -- sim --> F["Registra resultado<br/>e avança a etapa"]
    E -- "não · 72 h" --> G["Sobe para o<br/>líder da célula"]
    G --> H{"Feito?"}
    H -- sim --> F
    H -- "não · 5 dias" --> I["Sobe para o pastor"]
    I --> F
    F --> J["Próximas etapas da trilha Conexão:<br/>Café · MER HOME · Estudo Bíblico ·<br/>batismo · membresia · servir"]
```

## Fluxo 2. Relatório de célula em menos de 1 minuto

```mermaid
flowchart LR
    A["Push no fim do encontro"] --> B["Abre o relatório<br/>presenças já marcadas<br/>como na semana anterior"]
    B --> C["Ajusta presenças<br/>com um toque por pessoa"]
    C --> D["Visitantes:<br/>nome e telefone"]
    D --> E["Oferta (valor)"]
    E --> F["Enviar"]
    F --> G["Visitante vira pessoa<br/>e entra na consolidação"]
    F --> H["Presença conta<br/>para o alerta de afastamento"]
```

A meta de menos de 1 minuto vale para uma célula de 12 pessoas com 1 visitante, medida no celular. O relatório funciona sem internet e envia quando a conexão volta.

## Fluxo 3. Escala, confirmação e troca

```mermaid
flowchart LR
    A["Líder monta a escala<br/>a partir do modelo do culto"] --> B{"Conflito com outro<br/>ministério ou<br/>indisponibilidade?"}
    B -- sim --> A
    B -- não --> C["Publica: push para<br/>cada escalado"]
    C --> D{"Voluntário responde"}
    D -- confirma --> E["Lembrete 24 h antes"]
    D -- recusa --> A
    D -- "pede troca" --> F["Sistema sugere quem<br/>tem a mesma função<br/>e está livre"]
    F --> G["Colega aceita"]
    G --> H["Líder aprova"]
    H --> E
```

## Fluxo 4. Contribuição por Pix

O membro escolhe fundo e valor, recebe o QR e o copia e cola, paga no app do banco e recebe o comprovante quando o pagamento é confirmado. Se a pergunta 35 for aceita, o QR é gerado na própria chave CNPJ da igreja, sem taxa, e quem confirma é a tesouraria, pelo extrato ([ADR 0011](../adr/0011-pix-na-chave-cnpj.md)). Caso contrário, vale o fluxo com o Mercado Pago descrito na [arquitetura](02-arquitetura.md#fluxo-contribuição-por-pix-fase-1). Na Fase 2, a confirmação fica automática, e a mesma tela oferece "tornar mensal" pelo Pix Automático.

## Fluxo 5. Despesa com aprovação

```mermaid
flowchart LR
    A["Líder de ministério<br/>ou tesouraria<br/>lança a despesa"] --> B{"Valor ≥ R$ 100?"}
    B -- sim --> C{"Comprovante<br/>anexado?"}
    C -- não --> A
    C -- sim --> D
    B -- não --> D["Aguardando aprovação<br/>(alçada: pastor presidente)"]
    D --> E{"Pastor presidente"}
    E -- recusa --> F["Volta com motivo"]
    E -- aprova --> G["Tesouraria paga"]
    G --> H["Extrato Itaú (OFX)<br/>concilia o pagamento"]
```

## Fluxo 6. Kids: entrada e retirada

```mermaid
flowchart LR
    A["Responsável faz<br/>pré-check-in no app"] --> B["Na chegada, voluntário<br/>lê o QR do responsável"]
    B --> C["Imprime etiqueta da criança<br/>e canhoto com código"]
    C --> D["Criança na sala"]
    D -. "se precisar" .-> E["Voluntário chama<br/>o responsável<br/>(push e telão)"]
    D --> F["Na saída: código<br/>do canhoto"]
    F --> G{"Quem retira está<br/>autorizado?"}
    G -- sim --> H["Check-out registrado"]
    G -- não --> I["Bloqueia e chama<br/>o líder do Kids"]
```
