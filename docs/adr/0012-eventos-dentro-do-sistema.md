# 0012. EVENTMER dentro do sistema: níveis da equipe, QR e recepção

Status: Aceito · Data: 2026-12-01

## Contexto

O M5 traz o EVENTMER para dentro do sistema ([análise](../fase-0/08-analise-eventmer.md)). O EVENTMER tem os próprios usuários e quatro níveis por evento: responsável, administração, produção e recepção. Voluntários sem conta entram na recepção com um código. O QR do ingresso e o link "meus ingressos" são assinados com um segredo próprio (`QR_SECRET`).

No sistema, o acesso vem da matriz de permissões. A linha "Eventos: gestão" dá:
- edição em toda a igreja à secretaria e aos pastores;
- edição dos eventos do próprio ministério ao líder de ministério;
- edição ao voluntário atribuído ao evento (nota 9);
- só números à tesouraria e ao conselho fiscal (nota 5).

## Decisão

- **Nível dentro do evento:** o sistema calcula um nível por pessoa e evento, com as mesmas regras do EVENTMER:
  - administração: a secretaria e os pastores, em todos os eventos; o líder, nos eventos do ministério dele;
  - para o voluntário, o papel `volunteer` com escopo de evento dá o acesso, e uma tabela `event_team_member` guarda o nível que a equipe deu a ele (administração, produção ou recepção);
  - "só números" para quem só lê agregados.
- **O que cada nível faz:**
  - recepção: só faz check-in e não vê contatos;
  - produção: vê inscritos, corrige e reenvia ingressos, e desfaz qualquer entrada;
  - administração: configura, cancela e troca o código da recepção.
- **Planilha:** a exportação em CSV segue o ⤓ da matriz. Só a secretaria e o pastor presidente baixam; a equipe lê na tela.
- **Código da recepção:** continua sem conta. O voluntário recebe um token assinado com a chave do sistema, válido por 14 horas e só para o check-in daquele evento. O token deixa de valer quando o código é trocado. Ele vai no cabeçalho `X-Reception-Token`, separado do login, que usa cookie.
- **QR e links:** o formato do EVENTMER fica igual (`EVM1.<id>.<hmac>`), e o segredo é a variável `MER_EVENTS_QR_SECRET`. No dia da migração ela recebe o `QR_SECRET` do EVENTMER, e os QR e links já enviados continuam valendo. Vazia, é derivada da chave JWT do sistema, sem exigir configuração nova na homologação.
- **E-mails:** o ingresso sai pela caixa de saída do sistema (outbox), com um QR por pessoa embutido no e-mail. Se o envio falhar, a inscrição continua e o e-mail tenta de novo sozinho.
- **Lista de espera:** a vaga guardada vence em 24 horas e passa para o próximo. Isso acontece quando alguém abre a página do evento, como no EVENTMER, e também numa tarefa do worker a cada 5 minutos.

## Consequências

- Um voluntário pode estar na equipe de um evento sem enxergar nada do resto da igreja.
- A equipe do EVENTMER entra com o mesmo e-mail, sem senha, e recebe o nível dela no evento na migração (entrega 3).
- Mensagens editáveis, lembretes, equipe e "Teste geral" chegaram na entrega 2. Os lembretes saem pela caixa de saída, uma mensagem por inscrição, então uma falha não para as outras e o limite diário de e-mails é respeitado.
- Logo e banner do evento esperam o bucket de arquivos no R2 (as imagens não vão para o banco, como faziam no EVENTMER).

## Adendo (entrega 3, 01/12/2026)

- **Inscritos no cadastro:** o responsável e cada acompanhante viram pessoas, com status Visitante (resposta do pastor presidente em 01/12):
  - o responsável é ligado pelo e-mail;
  - os acompanhantes entram na família do responsável e são reaproveitados pelo nome dentro dela;
  - um celular igual com outro e-mail vai para a fila de revisão, sem fusão automática.
- **Migração:** os `public_id` do EVENTMER (hexadecimal de 32 caracteres) viram o mesmo UUID. A assinatura é conferida sobre o texto que veio no QR ou no link, então os ingressos antigos continuam válidos sem converter nada.
