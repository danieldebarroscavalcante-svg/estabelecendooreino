# Fase 0 · 6. Backlog priorizado

A Fase 1 tem 40 histórias em 7 marcos, na ordem em que serão entregues. Cada marco termina em homologação e só segue com a sua aprovação. As Fases 2 e 3 estão em épicos, a detalhar no fim da fase anterior.

Tamanho relativo: **P** até 2 dias · **M** 3 a 5 dias · **G** mais de uma semana.

## Itens sem fase no prompt

A seção 9 do prompt não colocava oração, carteirinha, ao vivo, planos de leitura e campanhas em nenhuma fase. Decisão (pergunta 34): carteirinha, ao vivo e planos de leitura entram na Fase 1; oração e campanhas entram na Fase 2.

## Marcos da Fase 1

```mermaid
flowchart LR
    M1["M1 · Fundação<br/>infra, design system,<br/>login, papéis, LGPD"]
    M2["M2 · Pessoas e cultos<br/>cadastro, famílias,<br/>presença, carteirinha"]
    M3["M3 · Células e cuidado<br/>relatório, jornada,<br/>afastados"]
    M4["M4 · Ministérios<br/>e escalas"]
    M5["M5 · Eventos<br/>EVENTMER no sistema<br/>e troca de hospedagem"]
    M6["M6 · Contribuições,<br/>comunicação e conteúdo"]
    M7["M7 · Painel e site<br/>abertura aos membros"]
    M1 --> M2 --> M3 --> M4 --> M6 --> M7
    M2 --> M5 --> M7
```

A produção existe desde o M1, ainda vazia. Os líderes começam a usar no fim do M3 (células e consolidação), e os membros recebem o convite no M7. O M5 pode correr em paralelo ao M3 e ao M4, porque depende só do cadastro de pessoas.

## M1 · Fundação

**F1-01 · Ambientes, CI e backups** · G
Como responsável técnico, quero homologação e produção na VPS com deploy automático, para entregar com segurança desde o primeiro dia.
- O push na `main` publica em homologação; uma tag `v*` publica em produção ([ADR 0005](../adr/0005-implantacao-na-vps.md)).
- O CI roda lint, testes do backend e do frontend e o teste de arquitetura dos módulos, e bloqueia o merge se algo falhar.
- O backup diário criptografado chega ao R2, e uma restauração em homologação fica documentada.
- `docker compose up` sobe o ambiente local completo com dados fictícios.

**F1-02 · Design system e guia vivo** · G
Como equipe, quero os componentes do design system numa página `/design`, para construir todas as telas com o mesmo padrão.
- Tokens em CSS variables para claro e escuro; nenhum componente com cor fixa.
- A página `/design` mostra botões, campos, listas agrupadas, sheets, tab bar, controles segmentados, toggles, busca, cartões e estados.
- Todo texto sobre laranja passa em contraste WCAG AA, verificado por teste automatizado.
- Movimento respeita `prefers-reduced-motion`.

**F1-03 · Login sem senha e com Google** · M
Como membro, quero entrar com um código enviado ao meu e-mail ou com minha conta Google, para não precisar lembrar senha.
- O código tem 6 dígitos, vale 10 minutos, é de uso único e bloqueia após 5 tentativas erradas.
- O link mágico do mesmo e-mail também funciona.
- O login com Google vincula a conta existente pelo e-mail verificado.
- A sessão segue o desenho do [ADR 0004](../adr/0004-autenticacao.md).

**F1-04 · 2FA para a gestão** · P
Como pastor presidente, quero que todo papel de gestão use 2FA, para proteger dados sensíveis.
- Quem recebe papel de líder de célula ou acima é obrigado a configurar TOTP no próximo login.
- São gerados 10 códigos de recuperação, mostrados uma vez.

**F1-05 · Papéis e escopos** · G
Como pastor presidente, quero atribuir papéis com escopo (célula, rede, ministério, igreja), para que cada um veja só o que lhe cabe.
- A matriz de [`04-matriz-de-permissoes.md`](04-matriz-de-permissoes.md) é implementada e coberta por testes, um por célula da matriz.
- O escopo vale na camada de dados: um teste chama a API de outra célula e recebe 404.
- Papéis sensíveis ficam pendentes até a aprovação do pastor presidente, e ninguém aprova o próprio papel.

**F1-06 · Auditoria** · M
Como pastor presidente, quero saber quem viu e alterou dados sensíveis e financeiros, para responder por eles.
- Alterações de cadastro, papel e financeiro, e leituras de dado pastoral ou de saúde, geram registro com autor, ação, registro e horário.
- O usuário de banco da API não consegue alterar nem apagar a auditoria; um teste confirma.

**F1-07 · LGPD completa** · G
Como membro, quero ver, corrigir, exportar e excluir meus dados pelo app, para exercer meus direitos.
- Termo de uso e política de privacidade aceitos no primeiro acesso, com a versão registrada.
- Consentimento por finalidade (comunicação, localização, foto, dados das crianças), revogável a qualquer momento.
- A exportação gera um arquivo com todos os dados da pessoa em até 15 dias, como pede a lei, e o alvo interno é 24 h.
- A exclusão anonimiza a pessoa e mantém só números agregados.
- Dados de criança só são gravados com o consentimento do responsável.

## M2 · Pessoas e cultos

**F1-08 · Cadastro de pessoas** · M
Como secretaria, quero cadastrar pessoas com os padrões brasileiros, para ter um cadastro único e limpo.
- CPF opcional, com validação de dígitos e unicidade; CEP preenche o endereço automaticamente, com digitação manual se a consulta falhar.
- Situações de cadastro e campos customizáveis são configuráveis no painel.
- A busca ignora acentos e acha por nome, apelido, telefone ou e-mail.

**F1-09 · Famílias** · M
Como membro, quero cadastrar meu cônjuge e meus filhos, para inscrever a família em eventos e no Kids.
- O responsável cadastra dependentes sem e-mail próprio.
- Uma pessoa pode estar em mais de uma família (filhos de pais separados).

**F1-10 · Campanha de cadastro** · M
Como secretaria, quero que os próprios membros se cadastrem com a família pelo celular, para montar o cadastro do zero em poucos domingos.
- Um link e um QR de cadastro, para projetar no culto e mandar nos grupos, levam ao cadastro com consentimento LGPD.
- O membro cadastra a si e à família de uma vez; o cadastro leva menos de 3 minutos.
- A secretaria vê quem se cadastrou, confirma a situação de cada pessoa e corrige dados.
- Cadastros duplicados (mesmo e-mail ou telefone) vão para revisão antes de gravar.

**F1-11 · Linha do tempo da pessoa** · M
Como pastor, quero ver a história de cada pessoa num lugar só, para cuidar melhor dela.
- Mostra presenças, etapas da jornada, células, ministérios, escalas e eventos, do mais recente para o mais antigo.
- Itens pastorais só aparecem para papel pastoral.

**F1-12 · "Sou visitante"** · P
Como visitante, quero deixar meu contato pelo site ou por um QR no culto, para que a igreja me procure.
- O formulário pede nome, telefone, como conheceu e consentimento de contato.
- A pessoa entra na trilha Visitante e gera a tarefa de consolidação (F1-14).

**F1-15 · Cultos fixos** · P
Como secretaria, quero cadastrar os cultos fixos, para que o sistema gere o calendário e as janelas de check-in.
- Cada culto fixo gera as ocorrências das próximas 8 semanas, e uma ocorrência pode ser cancelada ou movida.
- O sistema nasce com a agenda de domingo: Estudo Bíblico às 8h, Café às 9h (sem presença) e Culto às 10h.
- O link do YouTube pode ser associado a cada culto.

**F1-16 · Presença por QR** · M
Como voluntário da recepção, quero ler a carteirinha do membro, para registrar a presença no culto.
- Resultado em menos de 1 segundo, com verde, âmbar ("já registrado") ou vermelho.
- Busca por nome como plano B.
- Cada presença guarda a origem (QR, toque, manual).

**F1-17 · Check-in em um toque** · M
Como membro, quero fazer check-in com um toque ao abrir o app na igreja, para registrar minha presença sem fila.
- O botão aparece só dentro do raio do templo (padrão 80 m) e da janela do culto (30 min antes até o fim).
- A coordenada não é gravada nem registrada em log; um teste confirma.
- A localização só é pedida depois do consentimento específico, e o membro pode desligá-la no perfil.
- O líder pode corrigir a presença.

**F1-18 · Contagem de público** · P
Como recepção, quero contar adultos e crianças em cada culto, para ter o público total, inclusive de quem não faz check-in.

**F1-19 · Carteirinha digital** · P
Como membro, quero uma carteirinha no app com QR, para me identificar na recepção e em eventos.
- O QR leva um token opaco e revogável, sem dados pessoais.
- A secretaria pode revogar e reemitir.

## M3 · Células e cuidado

**F1-20 · MER HOME e mapa** · M
Como pastor, quero cadastrar os MER HOME, com a hierarquia quando ela existir, e um mapa público, para acompanhar os grupos e para que visitantes encontrem um.
- A interface usa o nome "MER HOME", configurável, no lugar de "célula".
- O líder marca o ponto no mapa; o público vê um ponto aproximado, dia e horário.
- As telas mostram só os níveis da hierarquia em uso.

**F1-21 · Relatório de célula em menos de 1 minuto** · M
Como líder de célula, quero enviar o relatório pelo celular em menos de 1 minuto, para não perder tempo com burocracia.
- Presenças vêm pré-marcadas como na semana anterior.
- Funciona sem internet e envia quando a conexão volta.
- Um teste de ponta a ponta mede o fluxo de 12 pessoas com 1 visitante abaixo de 60 segundos.
- Visitantes informados viram pessoas e entram na consolidação.

**F1-22 · Pedido para participar de célula** · P
Como visitante, quero pedir para participar de uma célula pelo mapa, para ser recebido por alguém.
- O líder recebe o pedido e aceita ou indica outra célula; o endereço exato só é enviado depois do aceite.

**F1-13 · Trilhas da jornada** · M
Como pastor, quero configurar as trilhas da jornada e suas etapas, para refletir o caminho da nossa igreja.
- A trilha inicial é a "Conexão", de 7 etapas ([dados iniciais](10-dados-iniciais.md#trilha-conexão)); outras trilhas podem ser criadas, e todas são editáveis.
- Cada etapa tem prazo opcional e pode ser concluída por ação manual ou automática (por exemplo, primeira presença em célula).

**F1-14 · Consolidação com prazo e escalonamento** · M
Como pastor, quero que nenhum visitante fique sem contato, para não perder ninguém.
- A tarefa de primeiro contato tem prazo de 48 h; sem conclusão, sobe para o líder em 72 h e para o pastor em 5 dias.
- Cada nível recebe push e e-mail.
- O consolidador registra o resultado do contato em dois toques.

**F1-23 · Alerta de membro afastado** · M
Como líder de célula, quero ser avisado quando alguém fica 3 semanas sem presença, para procurar a pessoa.
- O cálculo considera culto e célula; o prazo é configurável.
- O alerta vai ao líder da célula da pessoa, ou ao pastor se ela não tiver célula.
- O líder registra o contato, e o alerta fecha.

## M4 · Ministérios e escalas

**F1-24 · Ministérios e funções** · P
Como líder de ministério, quero cadastrar as funções e os membros do meu ministério, para montar as escalas.

**F1-25 · Escalas com conflitos** · G
Como líder de ministério, quero montar a escala a partir de um modelo por culto, para não refazer tudo toda semana.
- O sistema impede escalar alguém indisponível ou já escalado em outro ministério no mesmo horário, e mostra o motivo.
- Publicar envia push a cada escalado.

**F1-26 · Responder à escala** · M
Como voluntário, quero confirmar, recusar ou pedir troca pelo app, para organizar minha agenda.
- A troca sugere colegas da mesma função e livres; o colega aceita e o líder aprova.
- O voluntário marca períodos de indisponibilidade.
- Lembrete 24 h antes do culto.

## M5 · Eventos

**F1-27 · EVENTMER como módulo** · G
Como secretaria, quero gerenciar eventos no painel do sistema, com tudo o que o EVENTMER já faz.
- Os testes do EVENTMER, portados, passam no CI do sistema.
- A equipe do evento usa os papéis do sistema com escopo de evento; o código da recepção continua funcionando.
- As telas usam o novo design system.

**F1-28 · Inscritos viram pessoas** · M
Como pastor, quero que cada inscrito em evento entre no cadastro, para acompanhar quem a igreja alcança.
- Deduplicação por e-mail e telefone; casos duvidosos vão para uma fila de revisão, sem fusão automática.
- Pessoas novas vindas de eventos entram como visitantes, com o consentimento dado na inscrição.

**F1-29 · Migração e troca de hospedagem** · G
Como responsável técnico, quero trazer os dados e os endereços do EVENTMER para a VPS, sem quebrar links já divulgados.
- O script MySQL para PostgreSQL roda em homologação e confere a contagem de registros de cada tabela.
- `cantemos-frontend.vercel.app/e/*` e `/ingresso/*` redirecionam para os novos endereços.
- O `cantemos` é arquivado depois de 30 dias sem acesso aos endereços antigos.

## M6 · Contribuições, comunicação e conteúdo

**F1-30 · Contribuição por Pix** · G
Como membro, quero contribuir por Pix no app, para dar meu dízimo de qualquer lugar.
- O QR e o copia e cola aparecem em menos de 3 segundos, com fundo, valor e um identificador único.
- Se a pergunta 35 for aceita, o QR é gerado na chave CNPJ da igreja, sem intermediador, e a tesouraria confirma numa lista de contribuições aguardando conferência. Senão, o QR é do Mercado Pago, e a confirmação vem do webhook com assinatura válida, processado uma única vez.
- O comprovante chega por push e e-mail quando a contribuição é confirmada, e fica no histórico.

**F1-31 · Ofertas do culto** · P
Como tesouraria, quero lançar as ofertas recebidas no culto em dinheiro ou Pix na chave da igreja, para ter o total de entradas no mesmo lugar.

**F1-32 · Push e central de notificações** · M
Como membro, quero receber notificações no celular e revê-las numa central, para não perder avisos.
- No iPhone, o app ensina a instalar na tela inicial antes de pedir permissão (iOS 16.4 ou superior).
- O membro escolhe quais temas quer receber.

**F1-33 · Avisos segmentados** · M
Como líder, quero mandar avisos para a minha célula ou ministério, para comunicar sem depender de grupo de WhatsApp.
- Segmentos por ministério, célula, faixa etária e situação, com envio agendado.
- O líder só alcança o próprio escopo.

**F1-34 · E-mail transacional** · P
Como sistema, quero enviar e-mails pelo domínio `estabelecendooreino.com`, para que códigos de login cheguem na caixa de entrada.
- Envio pela Hostinger como `nao-responda@`, alias da `contato@`, com o SES pronto como alternativa por configuração ([ADR 0010](../adr/0010-email-transacional.md)).
- Um teste em produção confirma que o SMTP aceita o alias como remetente.
- Códigos de login passam na frente dos avisos em massa, e o sistema envia no máximo 1.500 e-mails por dia, metade do limite da caixa.
- SPF, DKIM e DMARC conferidos; endereços que voltam são marcados como inválidos.

**F1-35 · Mensagens e anotações** · M
Como membro, quero ouvir e ver as mensagens e fazer anotações pessoais nelas, para revisar depois.
- Áudio e esboço ficam no R2; o vídeo é o link do YouTube.
- As anotações são visíveis só para o dono.

**F1-36 · Devocionais** · P
Como pastor, quero publicar devocionais agendados, para que apareçam no início do app no dia certo.

**F1-37 · Ao vivo** · P
Como membro, quero assistir ao culto ao vivo no app, para acompanhar quando não puder ir.

**F1-38 · Planos de leitura** · M
Como membro, quero seguir um plano de leitura com sequência de dias, para criar o hábito.
- Cada dia mostra as referências e abre o texto na NAA ou NVI pela YouVersion ([pesquisa](09-pesquisas.md#bíblia-naa-e-nvi)).
- A sequência e o dia atual aparecem no início do app.

## M7 · Painel e site

**F1-40 · Painel de saúde inicial** · M
Como pastor presidente, quero ver a saúde da igreja numa tela, para decidir com dados.
- Membros ativos, frequência média, retenção de visitantes em 90 dias, conversão por etapa da jornada e células por status, com tendência de 4 e 12 semanas.
- Cada número abre a lista de pessoas que o compõem, respeitando as permissões.

**F1-41 · Site público** · M
Como visitante, quero conhecer a igreja pelo site, para saber onde e quando ir.
- Página inicial, cultos, mapa de células, mensagens e eventos, com Lighthouse acima de 90 em performance e acessibilidade.

## Fase 2 · Operação completa (épicos)

| Épico | O que entra |
|---|---|
| Apps nas lojas | Expo para iOS e Android, login com Apple, push nativo |
| Check-in automático | Geofence com permissão "sempre", regra de raio, janela e permanência |
| Financeiro completo | Plano de contas, centros de custo, contas a pagar e receber, alçadas, anexos, orçamento, fluxo de caixa, DRE, relatório de assembleia, fechamento de mês |
| Conciliação | Extrato OFX do Itaú, depois API |
| Pix Automático e cartão | Dízimo recorrente pelo provedor escolhido; cartão pelo Mercado Pago; PagBank como segundo provedor |
| Campanhas | Meta, termômetro público e prazo |
| Kids | Salas, pré-check-in, etiqueta, alerta de saúde, chamada e retirada com código |
| Patrimônio e reservas | Inventário com QR, manutenção, empréstimos, reservas sem sobreposição |
| Secretaria | Modelos de documento, cartas, declarações, atas, alerta de vencimento |
| Cursos e EBD | Turmas, aulas, presença, avaliações e certificado |
| Aconselhamento | Agenda pastoral, pedido pelo app, registro criptografado |
| Oração | Pedidos com níveis de privacidade (mural, intercessores, pastores, anônimo), "orei por você", testemunhos |
| WhatsApp oficial | Cloud API com modelos aprovados pela Meta |

## Fase 3 · Inteligência (épicos)

| Épico | O que entra |
|---|---|
| Assistente com IA | Busca na biblioteca de mensagens, rascunho de comunicados, resumo de relatórios de célula, sem dados pastorais |
| Previsão de afastamento | Sinal precoce a partir de frequência, escalas e célula |
| Relatórios avançados | Comparativos anuais e coortes de visitantes |
| Integração contábil | Exportação no formato do contador (pergunta 13) |
