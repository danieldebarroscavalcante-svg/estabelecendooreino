# Fase 1 · Acompanhamento

O marco M1 (fundação) foi aprovado em 29/11/2026 e o M2 (pessoas e cultos) em 01/12/2026. O M3 (MER HOME e cuidado) foi aprovado em 01/12/2026. O M4 (ministérios e escalas) foi aprovado em 01/12/2026. O M5 (eventos) foi aprovado em 01/12/2026. O M6 (contribuições, comunicação e conteúdo) foi aprovado em 01/12/2026 e o Pix real de R$ 1,00 foi pago e confirmado na homologação. O M7 (painel e site) foi aprovado em 01/12/2026, o que conclui os marcos do backlog da Fase 1. A homologação está no ar desde 30/11/2026 em https://hml.estabelecendooreino.com, publicada pelo deploy automático da branch `main`. O pastor presidente foi criado e entrou com código por e-mail e verificação em duas etapas.

## M1 · Fundação

| História | Situação | Como foi verificado |
|---|---|---|
| F1-01 Ambientes, CI e backups | Homologação no ar; backup para o R2 e restauração testados em 01/12/2026; falta agendar o backup diário | `docker compose up` subiu o ambiente completo com dados fictícios. CI e deploy escritos e validados como YAML. Backup e restauração testados de ponta a ponta com pasta local no lugar do R2 ([registro](../operacao/restauracoes.md)) |
| F1-02 Design system e guia vivo | Pronto | Página `/design`; teste automático de contraste AA com 44 pares de cor; revisão visual no celular e no computador, nos temas claro e escuro |
| F1-03 Login sem senha e com Google | Pronto; Google depende da credencial | Código de 6 dígitos com validade de 10 min, uso único e bloqueio na 6ª tentativa; link mágico; Google com PKCE, testado com respostas simuladas |
| F1-04 2FA para a gestão | Pronto | Configuração com QR, 10 códigos de recuperação mostrados uma vez e código que não pode ser reutilizado; fluxo percorrido no navegador |
| F1-05 Papéis e escopos | Pronto | Matriz em código conferida contra o documento, célula a célula (408 testes); papéis sensíveis pendentes até o pastor presidente; ninguém aprova nem remove o próprio papel sensível; a igreja nunca fica sem pastor presidente |
| F1-06 Auditoria | Pronto | O banco recusa alterar ou apagar registros (teste); papéis, consentimentos, logins, exportações e pedidos LGPD são registrados |
| F1-07 LGPD completa | Pronto | Aceite de termos e política com versão; consentimento por finalidade com base legal; exportação imediata; exclusão por pedido aprovado pelo pastor presidente, que anonimiza; nova versão dos termos ou consentimento obrigatório faltando travam o acesso até o aceite |

Números: 473 testes no backend com 92% de cobertura; lint e tipos limpos no web; 23 páginas geradas no build.

### Ficou para o marco em que faz sentido

- **Teste "API de outra célula responde 404" (F1-05):** o mecanismo de escopo está pronto e testado, mas células só existem no M3. O teste entra lá.
- **Dados de criança só com consentimento do responsável (F1-07):** a regra e o consentimento dado pelo responsável estão prontos e testados. A trava entra no cadastro de família, no M2.
- **Preferência de tema salva no perfil:** hoje fica no aparelho. Vai para o perfil no M2, com o cadastro completo da pessoa.

### Encontrado e corrigido durante o M1

- **LGPD para visitantes:** a matriz da Fase 0 não dava ao visitante com conta o direito de exportar os próprios dados e pedir exclusão. A LGPD garante isso a todo titular; matriz e código foram corrigidos juntos.
- **Acesso pastoral do supervisor:** com nota de restrição, ele teria o conteúdo pastoral liberado no banco. Agora só a leitura sem restrição libera.
- **Telas guardadas em memória:** o Next.js 16 mantém telas visitadas escondidas, com seus dados. Sair do app agora recarrega a página inteira, para nada da pessoa ficar num celular compartilhado.
- **Texto sobre o laranja:** branco sobre `#F26B1D` não passa no AA (3,05:1). O texto sobre o laranja é escuro, e o hover clareia (`#F47F3A`) em vez de escurecer.

## M2 · Pessoas e cultos (aprovado em 01/12/2026)

| Entrega | Histórias | Situação |
|---|---|---|
| 1 | F1-08 Cadastro de pessoas, F1-09 Famílias, F1-11 Linha do tempo | Na homologação desde 01/12/2026 |
| 2 | F1-10 Campanha de cadastro, F1-12 "Sou visitante" | Na homologação desde 01/12/2026 |
| 3 | F1-15 a F1-19: cultos fixos, presença por QR, check-in em um toque, contagem de público e carteirinha | Na homologação desde 01/12/2026 |

### Entrega 1 · o que testar

- **Painel → Pessoas** (secretaria e pastores): busca que ignora acentos e acha por nome, apelido, celular, e-mail ou CPF; filtro por situação; exportação em planilha (secretaria e pastor presidente); ficha com as abas Dados, Família e Linha do tempo.
- **Painel → Pessoas → Configurar:** situações de cadastro e campos adicionais (texto, número, data, sim ou não, lista de opções), com obrigatório e ativo.
- **App → Eu → Meus dados e Minha família:** o membro atualiza os próprios dados e cadastra cônjuge e filhos. Criança só entra com a autorização do responsável (LGPD, art. 14).

Como foi verificado: 38 testes novos no backend (511 no total na entrega 1, 94% de cobertura) e 5 no web, inclusive o que cada papel vê; percurso no navegador como secretaria, membro e administrador técnico, no computador e no celular, nos temas claro e escuro.

Regras que valem a pena saber:

- **CPF** é opcional, mas quando informado precisa ter os dígitos certos e não pode estar em outro cadastro.
- **CEP** preenche o endereço pelo ViaCEP. Se a consulta falhar, a tela avisa e a pessoa digita.
- **Tesouraria** vê só nome e CPF (nota 1 da matriz), sem família nem linha do tempo.
- **Líderes de MER HOME e de ministério** verão as pessoas do seu grupo a partir do M3, quando os grupos existirem.
- **Família:** quem é responsável ou cônjuge cuida dos dependentes sem e-mail próprio. Quem usa o app edita só os próprios dados. Uma pessoa pode estar em duas famílias (filhos de pais separados).
- **Linha do tempo:** hoje mostra cadastro, mudanças de situação e entradas e saídas de família. Presenças, MER HOME, ministérios e eventos entram conforme os marcos ficam prontos. Itens pastorais aparecem só para pastores.
- **Exclusão a pedido (LGPD):** a anonimização também desfaz os vínculos de família.

### Entrega 2 · o que testar

- **Painel → Pessoas → Campanha:** o QR e o link do cadastro da família e do "Sou visitante". O botão Projetar mostra o QR em tela cheia, para o telão.
- **Celular, sem entrar:** o QR do cadastro leva a `/cadastro`. A pessoa entra com o e-mail, completa celular, nascimento e endereço e cadastra a família (`/app/eu/completar`). O QR do visitante leva a `/visitante`: nome, celular, como conheceu, recado opcional e a autorização de contato.
- **Painel → Pessoas → Novos cadastros:** a fila de quem se cadastrou pelo app, foi cadastrado pela família ou deixou o contato como visitante. A secretaria confirma a situação de cada pessoa, junta cadastros repetidos ou descarta testes e spam.

Como foi verificado: 14 testes novos no backend (525 no total, 94% de cobertura); percurso no navegador do visitante pelo QR, do membro completando o cadastro com a família e da secretaria resolvendo a fila, sem erros no console.

Regras:

- **Mesmo e-mail:** quem entra no app com o e-mail que a secretaria já cadastrou numa única ficha sem conta assume essa ficha, sem criar outra. O código por e-mail prova que o e-mail é da pessoa.
- **Possível repetido:** mesmo e-mail ou mesmo celular de outra ficha. "Juntar" leva conta, família, linha do tempo, consentimentos e aceites para a ficha que fica, completa o que faltava nela e anonimiza a outra. Duas fichas que usam o app com e-mails diferentes não são juntadas pelo painel.
- **Descartar** apaga os dados de fichas sem conta (testes e spam). Fichas com conta só saem da fila.
- **"Sou visitante"** não exige login. Tem limite de 5 envios por hora por aparelho e um campo invisível contra robôs. A pessoa entra com a situação Visitante e com o consentimento "Contato da equipe". A trilha Visitante e a tarefa de consolidação chegam com a jornada, no M3; até lá, a fila de novos cadastros faz esse papel.
- **Política de privacidade v2 (rascunho):** inclui a finalidade "Contato da equipe", o prazo de 12 meses para o contato de visitante e a junção de cadastros repetidos. Quem já usa a homologação aceita a versão nova ao entrar.

### Entrega 3 · o que testar

**Antes de tudo, marque o templo:** Painel → **Cultos** → **Templo**. Abra no celular, dentro do templo, de preferência no meio do salão, e toque em **Marcar o templo aqui**. Sem isso, o check-in em um toque não aparece para ninguém.

- **Painel → Cultos:**
  - **Próximos:** as datas das próximas 8 semanas, com check-ins e público de cada uma. Também dá para cancelar uma data, mudar o horário de uma data só, pôr o link do YouTube ou um aviso, por exemplo "Santa Ceia".
  - **Cultos fixos:** a agenda de domingo já vem cadastrada (8h Estudo Bíblico, 9h Café sem presença, 10h Culto). Aqui se criam outros cultos fixos.
  - Abrindo um culto: a lista de presenças, com a origem de cada uma e a opção de tirar uma presença errada.
- **Painel → Recepção** (no celular de quem fica na porta):
  - **Carteirinha:** a câmera lê o QR e responde em verde (registrado), âmbar (já estava) ou vermelho (carteirinha inválida, substituída ou culto fora do horário).
  - **Nome:** o plano B, quando a pessoa não tem o celular à mão.
  - **Contagem:** botões +1 para adultos e crianças, salvos a cada toque.
- **App → Início:** durante o culto (de 30 minutos antes até o fim), quem ativou "Check-in por localização" em Privacidade e dados e está dentro do raio do templo vê o botão **Fazer check-in**.
- **App → Agenda:** os cultos das próximas 4 semanas, com o link do YouTube quando houver.
- **App → Eu → Carteirinha:** o QR de cada membro. A secretaria emite uma nova na ficha da pessoa (Painel → Pessoas), e a anterior deixa de valer na hora.

Como foi verificado:
- 18 testes novos no backend (543 no total, 94% de cobertura), entre eles um que confirma que a coordenada do celular não fica em nenhuma tabela nem em log.
- Percurso no navegador:
  - um membro longe do templo não vê o botão, e dentro do raio faz o check-in com um toque;
  - a recepção leu a carteirinha pela câmera, com uma câmera simulada mostrando o QR;
  - registro pelo nome, contagem salva e presença retirada na lista do culto, sem erros no console.

Regras:

- **Localização:**
  - só é pedida a quem deu o consentimento específico, e cada pessoa desliga em Privacidade e dados;
  - a posição vai ao servidor apenas para comparar com o templo e é descartada;
  - o raio padrão é 80 m, e a imprecisão do GPS amplia o raio no máximo em 50 m.
- **Presença única:** a mesma pessoa registrada por QR, toque e nome conta uma vez só. Uma presença retirada pode ser registrada de novo.
- **Quem faz o quê:**
  - o voluntário da recepção (papel Voluntário na igreja inteira) lê QR, procura pelo nome e conta o público;
  - secretaria e pastores também configuram os cultos e corrigem presenças;
  - visitante não tem check-in pelo app: a recepção registra pelo nome.
- **Carteirinha:**
  - o QR carrega só um código aleatório, sem nome, CPF ou qualquer dado pessoal;
  - o código fica guardado criptografado.
- **Leitor de QR:** a biblioteca `jsqr` (licença Apache 2.0) funciona também no iPhone, onde o leitor nativo do navegador não existe.

## M3 · MER HOME e cuidado (aprovado em 01/12/2026)

| Entrega | Histórias | Situação |
|---|---|---|
| 1 | F1-20 MER HOME e mapa, F1-22 Pedido para participar | Na homologação desde 01/12/2026 |
| 2 | F1-21 Relatório de MER HOME em menos de 1 minuto, sem internet | Na homologação desde 01/12/2026 |
| 3 | F1-13 Trilhas da jornada, F1-14 Consolidação, F1-23 Alerta de afastado | Na homologação desde 01/12/2026 |

### Entrega 1 · o que testar

- **Painel → MER HOME** (pastores criam e organizam; a secretaria vê todos):
  - **Novo grupo**, com dia e horário;
  - na página do grupo: endereço, ponto no mapa (toque no mapa ou "Usar minha localização"), participantes e **Tornar líder**;
  - aba **Estrutura**: supervisões e redes, só se a igreja quiser usar. Enquanto não houver, as telas mostram só os grupos.
- **Líder** (Painel → MER HOME): vê só o próprio grupo, edita dia, horário, endereço e ponto, adiciona participantes e responde aos **Pedidos**: aceitar, indicar outro grupo ou recusar. Em Pessoas, vê só quem participa do grupo.
- **Site público** `/mer-home` e botão **Encontre um MER HOME** na página inicial: mapa com ponto aproximado, dia, horário e bairro, e o formulário **Quero participar**.
- **App → Eu → MER HOME:** o grupo da pessoa, com endereço e liderança; sem grupo, o mapa para pedir para participar.

Como foi verificado:
- 13 testes novos no backend (554 no total, 94% de cobertura): alcance de líder, supervisor por supervisão e por rede, participante e visitante; mapa sem endereço e com ponto na grade; e-mail com endereço só depois do aceite.
- Percurso no navegador: o pastor cria o grupo, marca o ponto e define a líder; uma visitante pede pelo mapa no celular sem login; a líder aceita e recebe o endereço para mandar pelo WhatsApp; "Meu MER HOME" mostra o endereço; um visitante com conta pede pelo app. Sem erros no console.

Regras:

- **Liderança:**
  - líder é o papel "Líder de MER HOME" com o grupo como escopo, e usa a verificação em duas etapas;
  - a pessoa precisa ter entrado no app uma vez;
  - supervisor recebe o papel com a supervisão ou a rede como escopo, em Papéis e acesso, e alcança os grupos abaixo dela.
- **Endereço:** só participantes, líderes, supervisores e a gestão veem. Quem pede pelo mapa recebe o endereço por e-mail depois do aceite, e o líder também vê para mandar pelo WhatsApp.
- **Mapa público:**
  - mostra o ponto arredondado numa grade de cerca de 200 m, que indica só a região, nunca a casa;
  - grupos pausados ou que não recebem visitantes ficam fora do mapa.
- **Visitante no mapa:** quem pede sem conta entra como Visitante, com o consentimento de contato, e aparece também em Pessoas → Novos cadastros.
- **Restrição da nota 4:** a permissão do visitante sobre grupos vale só para o mapa público; a API não abre o detalhe de nenhum grupo para ele.
- **Mapas:** OpenStreetMap via Leaflet (licença BSD), sem chave e sem rastreamento.

### Entrega 2 · o que testar

- **Líder → Painel → MER HOME → grupo → Enviar relatório do encontro**, no celular:
  - a data já vem no último dia de encontro;
  - todos vêm marcados como no encontro anterior (no primeiro relatório, todos marcados); um toque desmarca quem faltou;
  - **+ Visitante:** nome e, se a pessoa autorizar, o celular;
  - oferta e observações ficam recolhidas, para não atrasar quem não usa;
  - **Enviar** fica fixo no rodapé, com o total de presentes.
- **Sem internet:** se o sinal cair ao enviar, o relatório fica guardado no celular e é enviado sozinho quando a conexão volta. Se a tela for reaberta sem sinal, ela usa a última lista guardada.
- **Correção:** enviar de novo para a mesma data substitui as presenças.
- **Supervisores, secretaria e pastores:** a aba **Relatórios** em Painel → MER HOME mostra quais grupos ainda não enviaram o relatório do último encontro. Cada grupo tem o histórico na própria página.

Como foi verificado:
- 8 testes novos no backend (562 no total);
- teste de ponta a ponta no navegador, no tamanho de um celular: grupo de 12 pessoas com 1 visitante enviado em 4 toques. O sistema respondeu em menos de 2 s, carregamento incluído; no ritmo de uma pessoa (1 s por toque e 6 letras por segundo), cerca de 7 a 8 s, bem abaixo do limite de 60 s;
- queda de internet simulada: o relatório ficou guardado e foi enviado quando a conexão voltou.

Regras:

- **Visitante do relatório:**
  - vira cadastro com a situação Visitante, entra na fila de Novos cadastros e passa a constar no grupo como "visitante" (vem pré-marcado no encontro seguinte);
  - o celular só é guardado se o líder confirmar que a pessoa autorizou o contato;
  - a tarefa de consolidação chega na entrega 3.
- **Envio duplicado:** cada relatório leva um identificador criado no celular, e um mesmo relatório enviado duas vezes é gravado uma só.
- **Datas:** só os últimos 60 dias, nunca uma data futura.
- **Quem faz o quê (matriz):**
  - o líder envia e vê o histórico do próprio grupo;
  - o supervisor e a secretaria só leem;
  - a tesouraria verá apenas os totais de oferta (nota 5), no marco financeiro.
- **Limite atual:** abrir o app pela primeira vez sem internet ainda não funciona; o modo offline completo chega com o app instalável e as notificações. O que funciona hoje é usar a lista guardada da última vez e enviar o relatório depois.

### Entrega 3 · o que testar

**Antes de tudo:** em Painel → **Cuidado** → **Configurar**, escolha a **equipe de consolidação**, ou seja, quem faz o primeiro contato com os visitantes. Pode ser qualquer pessoa cadastrada, mesmo sem função no painel.

- **Primeiro contato (F1-14):**
  - quem deixa o contato como visitante (formulário, QR, pedido pelo mapa ou relatório do MER HOME) entra sozinho na trilha **Conexão**, e o sistema abre uma tarefa de boas-vindas com prazo de 48 h para alguém da equipe, em revezamento;
  - a pessoa recebe o e-mail e abre **Cuidado → Minhas tarefas** (no app aparece "Tarefas de cuidado" em Eu): WhatsApp e ligação com um toque, e o resultado em dois toques (*Falei com a pessoa*, *Não atendeu*, *Número errado*, *Não quer contato*);
  - sem contato, a tarefa passa ao **líder do MER HOME** do visitante em 72 h e a **um pastor** em 5 dias, com e-mail a cada nível. Sem equipe ou sem grupo, ela já começa no nível seguinte.
- **Jornada (F1-13):**
  - a aba **Jornada** mostra cada pessoa na próxima etapa que falta, com atraso destacado;
  - na ficha da pessoa, a aba **Jornada** marca e desmarca as etapas manuais;
  - etapas automáticas: primeiro contato registrado, primeira presença num MER HOME, primeira presença no Estudo Bíblico, data de batismo no cadastro e situação Membro;
  - **Configurar** liga e desliga etapas e cria etapas novas; a API também permite novas trilhas.
- **Afastados (F1-23):**
  - o membro que já tinha vindo e ficou **3 semanas sem presença** (culto ou MER HOME) gera um alerta para o líder do MER HOME dele, ou para os pastores se ele não tiver grupo;
  - o líder registra o contato e o alerta fecha. Se a pessoa voltar, o alerta fecha sozinho;
  - o número de semanas se ajusta em **Configurar**.

Uma rotina do servidor faz tudo isso a cada 10 minutos: inscrever visitantes, concluir etapas automáticas, escalar tarefas atrasadas e abrir ou fechar alertas.

Como foi verificado:
- 16 testes novos no backend (578 no total, 95% de cobertura): escalonamento por tempo, etapas automáticas, alcance de líder e pastor, consolidador sem função e "não quer contato", que retira o consentimento;
- percurso no navegador: o pastor define a consolidadora; uma visitante deixa o contato pelo celular; a rotina abre a tarefa; a consolidadora a encontra no app e registra o contato; o pastor vê a jornada, marca a etapa do Café e trata um alerta de afastado. Sem erros no console.

Regras:

- **Quem entra sozinho na trilha:** só quem chegou por um canal de visitante. Membros que se cadastram na campanha também começam como Visitante, mas não recebem ligação de boas-vindas. Na ficha, quem acompanha inscreve qualquer pessoa numa trilha.
- **Sem histórico:** o alerta de afastado só vale para quem já teve presença registrada. No começo do uso, ninguém tem presença, e ninguém é "afastado".
- **"Não quer contato":** retira o consentimento de contato e encerra a trilha (LGPD).
- **Sem texto livre:** o registro de contato guarda só o resultado. Notas pastorais ficam para o módulo de cuidado pastoral, com criptografia.
- **Notificação:** por enquanto só por e-mail. A notificação no celular (push) chega com o app instalável.

## M4 · Ministérios e escalas

| Entrega | Histórias | Situação |
|---|---|---|
| 1 | F1-24 Ministérios e funções | Aprovada |
| 2 | F1-25 Escalas com conflitos, F1-26 Responder à escala | Aprovada |

### Entrega 1 · o que testar

- **Painel → Ministérios:**
  - os seis ministérios já vêm cadastrados (MER KIDS, SERMÃO, JOVENS CONECTADOS, MER TEENS, DIACONIA e LOUVOR MER);
  - funções só onde os dados iniciais falam delas: LOUVOR MER com voz, instrumentos e som; DIACONIA com recepção e check-in. As demais, cada liderança cadastra;
  - na página do ministério: **Adicionar pessoa** já com as funções; um toque numa função liga ou desliga para aquela pessoa; **Tornar líder**; cadastro e desativação de funções;
  - departamentos: um ministério novo pode ficar dentro de outro (um nível só), como um coral dentro do LOUVOR MER.
- **Líder de ministério:** vê e edita só o próprio ministério (e os departamentos dele). Em Pessoas, vê quem serve ali, e em Cuidado → Afastados, os alertas dessas pessoas.
- **App → Eu → Ministérios:** onde a pessoa serve e em quais funções.

Como foi verificado:
- 7 testes novos no backend (585 no total);
- percurso no navegador: o pastor adiciona uma pessoa ao LOUVOR MER com a função Voz, liga a função Som e a torna líder; a líder vê só o LOUVOR MER no painel e as próprias funções no app. Sem erros no console.

Regras:

- **Liderança:** líder de ministério é o papel com o ministério como escopo e usa a verificação em duas etapas. A pessoa precisa ter entrado no app uma vez.
- **Quem faz o quê:**
  - criar ministérios, ativar e desativar, organizar departamentos e definir lideranças: secretaria e pastores;
  - funções e pessoas: também a liderança do ministério.
- **Jornada:** entrar num ministério conclui sozinha a etapa "Servir num ministério" da trilha Conexão. A migration ajustou a trilha que já existia na homologação.
- **Centro de custo:** o centro de custo de cada ministério chega com o financeiro, na Fase 2.

### Entrega 2 · o que testar

- **Painel → Escalas** (liderança do ministério):
  - **Modelo por culto:** quantas pessoas de cada função o ministério precisa em cada culto fixo (ex.: LOUVOR MER no culto de domingo: 2 vozes, 1 som);
  - **Próximos cultos:** as próximas 8 semanas. **Montar escala** já traz o modelo e repete a equipe do mesmo culto na semana anterior, se ela estiver livre;
  - na escala, **Escalar** mostra quem tem a função: primeiro quem está livre, depois quem não pode, com o motivo (já escalado em outro ministério no mesmo horário, indisponível no período, função desligada);
  - **Publicar e avisar:** cada pessoa recebe um e-mail. Enquanto for rascunho, ninguém vê nem recebe aviso. Quem for escalado depois de publicar é avisado na hora;
  - **Trocas para aprovar:** trocas que o colega já aceitou.
- **App → Eu → Minhas escalas** (quem foi escalado):
  - **Confirmar**, **Não posso** (com motivo opcional; a liderança recebe um aviso) ou **Pedir troca** a um colega com a mesma função e livre no horário;
  - pedidos de troca recebidos: **Aceitar** ou **Não posso**;
  - **Quando não posso servir:** períodos de viagem, trabalho ou saúde. Nesses dias a liderança não consegue escalar a pessoa.
- **Lembrete:** cerca de 24 horas antes do culto, por e-mail, para quem ainda está na escala. Avisa também se a pessoa ainda não confirmou.
- **Secretaria e pastores:** veem todas as escalas, sem editar.

Como foi verificado:
- 7 testes novos no backend (592 no total);
- percurso no navegador: a líder do LOUVOR MER define o modelo, monta a escala, escala duas vozes e publica; o pastor confirma pelo celular; a outra voz pede troca e informa uma viagem; a líder aceita a troca no app e aprova no painel. A escala termina com a troca registrada. Sem erros no console.

Regras:

- **Conflito:** a mesma pessoa não fica em dois ministérios em cultos que se sobrepõem no horário. Conta quem está aguardando resposta ou confirmado; quem recusou ou trocou fica livre.
- **Troca:** o colega aceita e a liderança aprova. Só então a escala muda. Quem pediu sai como "Trocou" e o colega entra já confirmado. O histórico fica na escala.
- **Quem faz o quê** (linha "Escalas" da matriz):
  - liderança do ministério: monta, publica e aprova trocas no próprio ministério e nos departamentos dele;
  - secretaria e pastores: veem;
  - quem foi escalado: responde, pede troca e informa indisponibilidade só nas próprias escalas (nota 6), sem acesso ao painel.
- **Privacidade:** na troca e na escolha de quem escalar aparece só o nome, como na recepção.

Aviso só de desenvolvimento: o Next.js 16 mostra no console do `next dev` que não conseguiu validar a navegação instantânea das telas protegidas, porque elas esperam a sessão carregar. Não aparece no site publicado.

## M5 · Eventos

| Entrega | Histórias | Situação |
|---|---|---|
| 1 | F1-27 EVENTMER como módulo: evento, inscrição, ingresso, lista de espera e recepção | Aprovada |
| 2 | F1-27 Mensagens editáveis, lembretes, equipe do evento, números e "Teste geral" | Aprovada |
| 3 | F1-28 Inscritos viram pessoas, F1-29 Migração e troca de hospedagem | Aprovada (a troca em si depois de 19/12) |

O evento de 19/12 continua no EVENTMER atual. A troca dos endereços só acontece depois dele ([ADR 0012](../adr/0012-eventos-dentro-do-sistema.md)).

### Entrega 1 · o que testar

- **Painel → Eventos:**
  - **Novo evento**: nome, data e lugares. O evento nasce como rascunho, que só a equipe vê;
  - **Configurações**:
    - situação (rascunho, página no ar, inscrições abertas, encerradas);
    - horário do início e das portas, local e descrição;
    - lugares, margem para faltas, máximo por inscrição e cota de prioridade;
    - cotas reservadas (coral, equipe), com o total calculado na hora;
  - **Inscritos**: busca, reenvio do ingresso, cancelamento e a planilha (só para a secretaria e o pastor presidente);
  - **Lista de espera**: quem está na fila, quem foi avisado e até quando;
  - **Recepção**: o link e o código para os voluntários, e o botão para gerar um código novo.
- **Página pública** (`/e/<nome-do-evento>`):
  - a inscrição da família, com faixa etária e atendimento prioritário para cada pessoa;
  - quando lota, a lista de espera aparece;
  - "Já se inscreveu?" reenvia o ingresso.
- **Ingresso** (link do e-mail): um QR Code por pessoa. Dá para cancelar só um ingresso ou a inscrição inteira; a vaga liberada chama o próximo da fila.
- **Recepção** (`/recepcao/evento/<nome-do-evento>`):
  - o voluntário entra com o nome e o código, ou entra direto se é da equipe e já está logado;
  - lê o QR com a câmera ou busca pelo nome;
  - "Entrar todos" registra a família de uma vez;
  - mostra os contadores de presentes, inscritos e lugares.
- **E-mails:** ingresso com os QR Codes, entrada na lista de espera e "abriu vaga". Na homologação, só chegam para os e-mails da lista de teste.

Como foi verificado:
- 48 testes novos no backend (640 no total), portados dos testes do EVENTMER:
  - lotação sem passar do limite;
  - prioridade que cai na cota geral quando lota;
  - uma inscrição por e-mail;
  - cancelamento parcial;
  - lista de espera com vaga guardada e vencida;
  - check-in que não deixa entrar duas vezes;
  - quem pode desfazer uma entrada;
  - níveis da equipe;
- percurso no navegador:
  1. a secretaria cria e abre o evento;
  2. uma família se inscreve pelo celular e recebe dois QR Codes;
  3. o evento lota e a próxima pessoa entra na lista de espera;
  4. um cancelamento chama a fila;
  5. a voluntária entra com o código e registra a família pelo nome;
  6. a página do ingresso mostra "Já entrou".

  Sem erros no console.

Regras:

- **Quem faz o quê** (linha "Eventos: gestão" da matriz):
  - secretaria e pastores administram todos os eventos;
  - o líder de ministério administra os eventos do ministério dele;
  - a tesouraria e o conselho fiscal veem só os números;
  - o voluntário atribuído a um evento trabalha nele no nível que a equipe deu: administração, produção ou recepção. A tela da equipe chega na entrega 2.
- **Recepção sem conta:** o código vale só para o check-in daquele evento. O voluntário não vê e-mails nem telefones e desfaz só as próprias leituras.
- **QR e links do EVENTMER:** o formato é o mesmo. No dia da migração, o segredo do EVENTMER vem para o sistema e os ingressos já enviados continuam valendo.

### Entrega 2 · o que testar

Na página do evento (**Painel → Eventos → evento**), as abas novas:

- **Números e lembretes:**
  - inscritos, presentes, famílias, atendimento prioritário e cancelados;
  - por faixa etária, por origem, por dia e a lista de espera;
  - aviso quando um ingresso ainda não saiu por e-mail;
  - os botões **Faltam poucos dias** e **É amanhã!**: o lembrete vai para todas as inscrições ativas, com os QR Codes de novo, e o progresso aparece na tela (enviados e falhas).
- **Mensagens:** os cinco e-mails do evento: ingresso, os dois lembretes, entrada na lista de espera e "abriu vaga".
  - Para cada um dá para mudar assunto, título, texto e botão, com prévia ao lado.
  - Um toque insere os campos automáticos, como `{nome}`, `{data}` e `{codigo}`.
  - **Enviar teste para mim** manda um exemplo para o seu e-mail.
  - **Voltar ao padrão** desfaz a personalização.
- **Teste geral:** cria uma inscrição de teste com três pessoas (uma com atendimento prioritário), mesmo com o evento em rascunho, e o ingresso vai para o seu e-mail.
  - Leia um QR na recepção para conferir a entrada.
  - **Apagar testes** devolve as vagas e apaga as entradas de teste.
  - Testes não recebem lembretes e não entram nos números nem na planilha.
- **Equipe:** adicionar voluntários ao evento, em recepção, produção ou administração. A pessoa precisa ter entrado no app uma vez e recebe um e-mail. Dá para trocar o nível e tirar da equipe.
- **Quem está na equipe:** vê só este evento no painel, no nível que recebeu. Quem está na recepção tem o atalho **Abrir a tela da porta**.

Como foi verificado:
- 14 testes novos no backend (654 no total), portados de `test_messages_identity`, `test_broadcasts_stats`, `test_test_registration` e `test_team` do EVENTMER;
- percurso no navegador, sem erros no console:
  1. a secretaria personaliza o e-mail do ingresso, vê a prévia e envia um teste;
  2. adiciona uma voluntária na recepção, que recebe o e-mail;
  3. cria e apaga um Teste geral;
  4. manda o lembrete "É amanhã!" (1 de 1 enviado);
  5. a voluntária vê só Configurações e Números.

Regras:

- **Lembretes:** cada inscrição vira uma mensagem na caixa de saída. Uma falha conta como falha e não para as outras. Se o limite diário de e-mails chegar, o envio continua sozinho no dia seguinte.
- **Equipe:** o acesso vem do papel de voluntário com escopo do evento (ADR 0012). Tirar da equipe revoga o papel.
- **Logo e banner do evento:** ficam para quando o bucket `mer-arquivos` do R2 estiver pronto. O nome e o tema do evento já aparecem na página pública.

### Entrega 3 · o que testar

- **Inscritos viram pessoas** (resposta de 01/12: o responsável e a família):
  - o responsável entra no cadastro como visitante, com nome, e-mail e celular;
  - com um e-mail que já existe no cadastro, a inscrição liga a essa pessoa;
  - com o mesmo celular de outra pessoa, mas outro e-mail, o cadastro vai para **Pessoas → Novos cadastros** como "Possível cadastro repetido", origem "Inscrição em evento". Nada é juntado sozinho;
  - cada acompanhante vira uma pessoa na família do responsável (criança como filho ou filha; os demais como "outro");
  - quem já está na família com o mesmo nome é reaproveitado, então a família que vai a vários eventos não se repete;
  - na linha do tempo aparecem "Inscrição no <evento>" e, depois da porta, "Esteve no <evento>";
  - as inscrições do Teste geral não entram no cadastro.
- **Formulário de inscrição:** o aviso agora diz que quem se inscreve entra no cadastro da igreja como visitante.
- **Política de privacidade:** rascunho v3, com a inscrição em eventos nas finalidades e no prazo de guarda (12 meses depois do evento, para quem não tem outro vínculo). Na homologação, cada pessoa vai ver o pedido de aceite da versão nova no próximo acesso.
- **Migração do EVENTMER:** o comando `migrate-eventmer` e o roteiro do dia em [`docs/operacao/migracao-eventmer.md`](../operacao/migracao-eventmer.md). Dá para fazer o ensaio na homologação a qualquer momento, sem mexer no EVENTMER. A troca de verdade acontece depois de 19/12 e depende da produção no ar.
- **Redirecionamentos:** o projeto da Vercel em `infra/eventmer-redirects`, para publicar só no dia da troca.

Como foi verificado:
- 10 testes novos no backend (664 no total):
  - ligação por e-mail;
  - fila de revisão pelo celular;
  - família criada e reaproveitada;
  - Teste geral fora do cadastro;
  - linha do tempo na entrada;
  - religação das inscrições antigas;
- a migração ensaiada com um banco no formato do EVENTMER:
  - as contagens batem;
  - as datas ficam no fuso certo (21h30 UTC vira 18h30 em São Paulo);
  - o QR e o link "meus ingressos" assinados pelo EVENTMER continuam valendo;
  - a equipe chega com o nível certo e entra na recepção;
  - rodar de novo não duplica nada;
  - uma entrada perdida no caminho faz a migração parar sem gravar nada.

Pendências:
- **Prazo de guarda:** os 12 meses de guarda (dos visitantes e agora dos inscritos em eventos) ainda não têm a rotina que apaga os dados sozinha. Ela entra junto com a revisão jurídica, antes da produção.
- **Imagens:** logo e banner dos eventos dependem do bucket `mer-arquivos` no R2.

## M6 · Contribuições, comunicação e conteúdo

| Entrega | Histórias | Situação |
|---|---|---|
| 1 | F1-30 Contribuição por Pix, F1-31 Ofertas do culto | Aprovada, com o teste do Pix real pendente |
| 2 | F1-32 Push e central de notificações, F1-33 Avisos segmentados, F1-34 E-mail transacional | Aprovada |
| 3 | F1-35 Mensagens e anotações, F1-36 Devocionais, F1-37 Ao vivo, F1-38 Planos de leitura | Aprovada |

### Entrega 1 · o que testar

- **App → Contribuir:**
  - escolha o fundo (Dízimo, Oferta ou Missões) e o valor, e toque em **Gerar Pix**;
  - aparecem o QR Code e o botão **Copiar código Pix**. O Pix é na chave CNPJ da igreja, no Itaú, sem intermediário (ADR 0011);
  - **Não vou pagar este Pix** tira o pedido da lista da tesouraria;
  - **Minhas contribuições** mostra o histórico, o total confirmado no ano e, nas confirmadas, o **comprovante** (dá para imprimir ou salvar em PDF).
- **Painel → Tesouraria:**
  - os totais do mês por fundo: contribuições, ofertas do culto e total;
  - **Conferir Pix**: os Pix gerados no app. Procure no extrato o valor e o nome e clique em **Confirmar**, com a data do extrato e o valor que caiu, se for diferente. O membro recebe o comprovante por e-mail, com o número do recibo. **Não achei** tira o Pix da lista;
  - **Contribuições do mês**: as confirmadas, com nome e CPF, e a **Planilha**. **Lançar contribuição** serve para o que chegou fora do app, como envelope com nome, Pix direto na chave ou transferência; sem pessoa, fica anônima;
  - **Ofertas do culto**: o lançamento do que foi recebido no culto, em dinheiro ou Pix, com quem contou;
  - **Fundos**: criar e desligar fundos.
- **Quem vê o quê** (matriz):
  - tesouraria: confere, lança e exporta;
  - pastor presidente: vê nomes e valores e exporta, mas não confirma;
  - pastores e conselho fiscal: só os totais por fundo e mês (nota 10);
  - cada membro: só as próprias contribuições.

**Teste importante antes da produção:** gere um Pix de R$ 1,00 no app e pague pelo app do banco. Confira se o banco mostra o recebedor e o valor certos. Depois confirme na tesouraria e veja o comprovante chegar.

Como foi verificado:
- 9 testes novos no backend (673 no total):
  - o QR segue o padrão BR Code do Banco Central, com CRC conferido pelo valor de referência;
  - fluxo do membro e limites de valor;
  - confirmação com número de recibo em sequência e e-mail;
  - valor corrigido na confirmação;
  - "não achei" e Pix vencidos (30 dias);
  - lançamento manual e anônimo;
  - ofertas e totais do mês;
  - quem vê o quê;
- percurso no navegador, sem erros no console:
  1. o membro gera um Pix de R$ 100 pelo celular e copia o código;
  2. a tesouraria confirma e lança R$ 320,50 de oferta;
  3. os totais mostram R$ 420,50;
  4. o membro abre o comprovante nº 2026-000001, que também chegou por e-mail.

Regras:

- **Recibo:** número em sequência por ano (2026-000001), sem buracos, gerado só na confirmação.
- **Pix não pago:** sai da lista de conferência depois de 30 dias, como "não encontrada". A tesouraria ainda pode confirmar se ele aparecer no extrato.
- **Fase 2:** a confirmação automática pela API Pix do Itaú (pergunta 32) e o Pix Automático mensal.

### Entrega 2 · o que testar

- **App → Eu → Avisos e notificações** (o número ao lado mostra os não lidos):
  - **central:** avisos da igreja e dos seus grupos, escalas e comprovantes. Toque para ler o texto inteiro; **Marcar tudo como lido**;
  - **Notificações no celular:** **Ativar notificações** pede a permissão (só depois do toque), e **Enviar um teste** confirma que o celular mostra;
  - **iPhone:** fora da tela de início, o app mostra o passo a passo para instalar (Compartilhar → Adicionar à Tela de Início) antes de pedir a permissão. Exige iOS 16.4 ou mais novo;
  - **O que chega no celular:** liga e desliga por tema (avisos, escalas, eventos, comprovantes, cuidado). A central continua recebendo tudo.
- **Painel → Avisos** (liderança):
  - **Para quem:** MER HOME e ministérios, com filtro opcional de situação e idade, e o contador de quantas pessoas alcança;
  - **Envio:** agora ou agendado, e com e-mail se quiser;
  - **Enviados e agendados:** o histórico, com cancelamento do que ainda não saiu;
  - **Quem alcança o quê:** o líder de MER HOME só a própria célula; o supervisor, a supervisão ou a rede; o líder de ministério, o ministério; a secretaria e os pastores, qualquer grupo e a igreja toda.
- **Quem recebe o quê:**
  - a central recebe todo mundo do grupo;
  - celular e e-mail só recebem quem aceitou "Avisos e comunicados";
  - cadastros de pessoas falecidas nunca recebem aviso.
- **Escalas e comprovantes** agora também caem na central e no celular.
- **E-mail:** os e-mails em massa passam a pular endereços que já voltaram (devolução). O sistema lê a pasta "Devoluções" da caixa `contato@` por IMAP a cada hora.

Como foi verificado:
- 9 testes novos no backend (682 no total):
  - central e leitura;
  - push com preferências e aparelho que o navegador esqueceu;
  - aviso para a igreja toda com e sem consentimento;
  - alcance do líder de célula e do ministério, com filtros de idade e situação;
  - aviso agendado e cancelamento;
  - escalas e recibos na central;
  - leitura de devolução e o e-mail em massa que pula o endereço devolvido, enquanto o código de login continua saindo;
  - pessoa falecida fora do alcance;
- percurso no navegador, sem erros no console: a secretaria manda um aviso para a igreja toda (33 pessoas), o membro vê o aviso na central com o contador, lê o texto e desliga o tema "Escalas".

Pendências antes de testar o push de verdade:
- **Chaves do Web Push:** na VPS, rode `python -m app.cli vapid-keys` no contêiner da API e ponha as duas linhas (`MER_VAPID_PUBLIC_KEY` e `MER_VAPID_PRIVATE_KEY`) no `app.env` da homologação. A chave privada fica só lá; não mande por chat. Sem as chaves, o cartão de notificações no celular não aparece e a central funciona normalmente.
- **Filtro de devoluções:** na `contato@`, crie a pasta `Devolucoes` e um filtro que mova para ela as mensagens de devolução endereçadas a `nao-responda@` (ADR 0010). Sem a pasta, o sistema só registra um aviso no log.
- **Teste no celular:** o push só funciona em endereço seguro (https), então teste na homologação e não no computador local.

### Entrega 3 · o que testar

- **Painel → Conteúdo** (secretaria e pastores):
  - **Mensagens:** título, pregador, data, link do vídeo no YouTube, link do áudio, passagens, esboço e série. Dá para guardar como rascunho;
  - **Devocionais:** cada um aparece no início do app no dia marcado, e só um por dia;
  - **Planos de leitura:** uma linha por dia e, com mais de uma passagem, separadas por ponto e vírgula (`Salmos 2; Salmos 3`).
- **App → Conteúdo:**
  - **ao vivo:** o cartão do culto no canal do YouTube; vira "Ao vivo agora" enquanto um culto está na janela de check-in;
  - **Mensagens:** o vídeo toca dentro do app, com o áudio, as passagens e o esboço;
  - **minhas anotações:** ficam na própria mensagem, salvam sozinhas e só a pessoa vê (nem a secretaria);
  - **Devocionais:** os dos dias que já passaram;
  - **Planos:** começar, marcar cada dia como lido (e desmarcar) e sair do plano.
- **Início do app:** o devocional de hoje, o aviso de "Ao vivo agora", a leitura do dia de cada plano em andamento com **Marcar como lido** e a sequência de dias seguidos. A sequência continua se a pessoa leu ontem e ainda não leu hoje.
- **Passagens da Bíblia:** o sistema não copia o texto da NAA nem da NVI. Cada passagem tem **Ler na NVI** e **Outra versão**, que abrem a YouVersion (pesquisa da Fase 0, sem licença necessária).

Como foi verificado:
- 5 testes novos no backend (687 no total):
  - mensagem com série e anotações privadas, inclusive para a secretaria;
  - rascunho que o membro não vê e link inseguro recusado;
  - devocional que só aparece no dia;
  - cartão ao vivo pela janela do culto;
  - plano com progresso, sequência, desfazer, concluir e sair;
- percurso no navegador, sem erros no console:
  1. a secretaria publica uma mensagem, um devocional e um plano;
  2. o membro abre a mensagem, vê o vídeo, as passagens e o esboço e escreve uma anotação, que continua ali depois de recarregar;
  3. começa o plano e marca o dia 1;
  4. o início do app mostra o devocional de hoje, "dia 2 de 3" e a sequência.

Pendências:
- **Áudio e esboço em arquivo:** dependem do bucket `mer-arquivos` no R2. Por enquanto o áudio é um link e o esboço é texto.
- **Texto da NAA e da NVI no app:** só com autorização da SBB e da Biblica. A pesquisa recomenda o e-mail de pedido de termos, que posso redigir.
- **Planos prontos:** o sistema não traz planos de leitura prontos. A igreja cadastra os dela.

## Para publicar a homologação

O guia completo está em [`docs/operacao/implantacao.md`](../operacao/implantacao.md). A igreja precisa providenciar:

1. ✅ VPS KVM 2 (30/11/2026): Ubuntu 26.04, Docker, usuário `deploy`, firewall e Caddy. DNS de `@`, `www` e `hml` apontando para ela.
2. ✅ Cloudflare R2 (29/11/2026): conta criada, bucket `mer-backups` com regra de apagar após 30 dias e chave de acesso só de leitura e gravação nele. O bucket `mer-arquivos` foi criado em 01/12/2026.
3. Criar o alias `nao-responda@estabelecendooreino.com` na caixa `contato@`.
4. Opcional: credencial do login com Google.
5. GitHub ([passo a passo](../operacao/contas.md#github)): ✅ ambientes `homologacao` (só a `main`) e `producao` (aprovação do pastor presidente, só tags `v*`). ✅ Os quatro segredos, a branch `main` como padrão e a regra `main protegida` (30/11/2026): só entra por pull request com os dois checks do CI verdes; sem apagar nem forçar push.
6. Antes da produção: revisão do termo de uso e da política de privacidade por um advogado. Hoje eles são rascunho, e a produção se recusa a subir com rascunho.

## Pendências antes da produção

Itens que não bloqueiam o desenvolvimento, mas precisam ser fechados antes de a igreja usar o sistema de verdade:

- **Pix real (M6):** gerar um Pix de R$ 1,00 no app da homologação, pagar pelo app do banco e conferir o recebedor e o valor. Depois confirmar na tesouraria e ver o comprovante. Foi testado só pela conferência do código do QR contra o padrão do Banco Central.
- ~~**Devoluções de e-mail (M6):** pasta `Devolucoes` e filtro na caixa `contato@` (ADR 0010).~~ Feito em 01/12/2026.
- **Revisão jurídica** concluída no texto: termo de uso v2 e política de privacidade v4 (sem o aviso de rascunho), com a rotina de eliminação após 12 meses, notas pastorais criptografadas e conta só para maiores de 18 anos. Falta a lista de providências que não são de texto, em `docs/juridico/providencias-lgpd.md`.
- ~~**Bucket `mer-arquivos` no R2**~~ criado em 01/12/2026. Falta só a chave de acesso e ligar o sistema a ele, para logo e banner de eventos, áudio e esboço em arquivo.
- **Bíblia no app:** decidido usar só a NVI. Falta confirmar a licença da Biblica na YouVersion Platform (ver `docs/juridico/biblia-nvi.md`).
- **Troca do EVENTMER:** só depois do evento de 19/12 e com a produção no ar ([roteiro](../operacao/migracao-eventmer.md)).

## M7 · Painel e site

| História | Situação | Como foi verificado |
|---|---|---|
| F1-40 Painel de saúde inicial | Pronto | Na "Visão geral" do painel: membros ativos (e novos), frequência média por culto, visitantes que voltaram em 90 dias, células por situação e conversão por etapa da jornada, com 4 ou 12 semanas e comparação com o período anterior. Cada número abre a lista de pessoas (ou de células) dentro do alcance de quem está vendo: líder de MER HOME só vê o seu grupo, supervisor a sua rede, secretaria e pastores a igreja toda. Tesouraria e conselho fiscal veem só os totais, sem nomes (nota 5 da matriz). 4 testes automáticos de alcance e conta; conferido no navegador com pastor presidente e tesoureira |
| F1-41 Site público | Pronto | Página inicial, Cultos, Mapa dos MER HOME (já existia), Mensagens (com vídeo e áudio) e Eventos, tudo sem entrar. Os dados vêm de `/public/site`, que só entrega o que já é público (nunca anotações, rascunhos, endereço de grupo ou pessoas). Lighthouse no celular (build de produção): início 98/100, cultos 91/100, mensagens 94-100/100, eventos 96/100, mapa 97/100 em desempenho; acessibilidade 100 em todas. O vídeo do YouTube só carrega quando a pessoa aperta o botão |

### O que testar no M7

1. Em https://hml.estabelecendooreino.com/painel, veja o bloco "Saúde da igreja" e troque entre 4 e 12 semanas. Toque num número e confira a lista de pessoas. Os números ficam baixos até haver cultos com presença registrada.
2. Entre com a conta da tesoureira: o bloco aparece, mas sem botão para ver nomes.
3. Abra a página inicial sem entrar e navegue por Cultos, Mensagens, Eventos e MER HOME. Para aparecer algo em Mensagens e Eventos, publique uma mensagem em Painel > Conteúdo e abra um evento em Painel > Eventos.

### Regras e decisões do M7

- O painel não guarda nada: cada número é calculado na hora a partir de pessoas, presenças, jornada e células, pelas funções de cada módulo (ADR 0001).
- Retenção: dos visitantes cuja primeira presença caiu na janela que terminou há 90 dias, quantos voltaram em até 90 dias da primeira vez.
- As mensagens públicas mostram título, pregador, data, série, vídeo e áudio. Esboço e anotações continuam só dentro do app.

## Próximo marco

O M7 fecha a Fase 1 do backlog. Depois da aprovação: pendências antes da produção (lista acima) e a virada para o domínio de produção.
