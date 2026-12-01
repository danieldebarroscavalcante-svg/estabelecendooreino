# Migração do EVENTMER

Roteiro da troca do EVENTMER para o sistema (M5, F1-29). A decisão e os riscos estão na [análise](../fase-0/08-analise-eventmer.md#5-migração-do-banco) e no [ADR 0012](../adr/0012-eventos-dentro-do-sistema.md).

## Antes de marcar a data

- [ ] O evento de 19/12/2026 já aconteceu e não há evento com inscrição aberta no EVENTMER.
- [ ] A produção (`estabelecendooreino.com`) está no ar. Ela depende da revisão do termo de uso e da política de privacidade por um advogado.
- [ ] O ensaio em homologação (abaixo) terminou sem nenhuma linha "PROBLEMA".
- [ ] Opcional: o bucket `mer-arquivos` no R2, para trazer o logo e o banner dos eventos. Sem ele, os eventos chegam sem imagens e o relatório conta quantas ficaram de fora.

## O que o comando faz

`python -m app.cli migrate-eventmer` lê o banco do EVENTMER e copia os eventos que ainda não existem no sistema:

- sessões, cotas, inscrições, ingressos e entradas;
- lista de espera, mensagens personalizadas e lembretes já enviados;
- a equipe do evento:
  - o responsável e os administradores da igreja no EVENTMER viram administração;
  - a produção vira produção, e a recepção vira recepção;
  - cada pessoa entra com o mesmo e-mail, sem senha, e recebe um e-mail avisando;
- os inscritos entram no cadastro como visitantes:
  - o mesmo e-mail liga ao cadastro que já existe;
  - o mesmo celular com outro e-mail vai para a fila de revisão.

No fim, ele confere duas coisas:

- os registros de cada tabela;
- as reservas e as entradas de cada sessão.

Se algo não bater, nada é gravado. Sem `--commit`, é só ensaio: ele mostra o relatório e desfaz tudo.

## 1. Ensaio em homologação

Faça isso pelo terminal da VPS, como no [guia de implantação](implantacao.md). A senha do banco do EVENTMER é digitada só lá: não mande por chat, e-mail nem WhatsApp.

1. No console do Aiven, abra o serviço MySQL do EVENTMER e baixe o certificado (**CA certificate**, arquivo `ca.pem`). Salve como `/srv/mer/hml/aiven-ca.pem` na VPS.
2. Ainda no Aiven, anote host, porta, usuário, senha e nome do banco.
3. Na VPS, dentro de `/srv/mer/hml`, copie o certificado para dentro da API:

   ```bash
   docker compose -p mer-hml cp aiven-ca.pem api:/tmp/aiven-ca.pem
   ```

4. Rode o ensaio, trocando os valores entre `<>` pelos do Aiven:

   ```bash
   docker compose -p mer-hml exec api python -m app.cli migrate-eventmer --actor danieldebarroscavalcante@gmail.com --source 'mysql+pymysql://<usuario>:<senha>@<host>:<porta>/<banco>?ssl_ca=/tmp/aiven-ca.pem'
   ```

5. Leia o relatório. Nas seções "Registros por tabela" e "Por sessão", os dois números de cada linha precisam ser iguais, e não pode aparecer nenhuma linha "PROBLEMA".
6. Para conferir na tela, rode de novo com `--commit` no fim. Depois abra **Painel → Eventos** na homologação e confira o CANTEMOS 2026: inscritos, entradas e equipe.

## 2. Dia da troca, na produção

1. No painel do EVENTMER, deixe todos os eventos como "Inscrições encerradas".
2. No Render, abra o serviço `eventmer-api`, vá em **Environment** e copie o valor de `QR_SECRET`.
3. Na VPS, acrescente esse valor ao arquivo da produção. Com o mesmo segredo, os QR Codes e os links "meus ingressos" já enviados continuam valendo.

   ```bash
   echo 'MER_EVENTS_QR_SECRET=<valor do QR_SECRET>' >> /srv/mer/prod/app.env
   ```

4. Reinicie a API e o worker para ler o novo valor:

   ```bash
   docker compose -p mer-prod up -d api worker
   ```

5. Rode o mesmo comando do ensaio, agora com `-p mer-prod` e `--commit`, e confira o relatório.
6. Na Vercel, abra o projeto `cantemos-frontend` e troque o site antigo pelos redirecionamentos:
   1. em **Settings → Git**, conecte o repositório `estabelecendooreino`;
   2. em **Settings → Build and Deployment**, use `infra/eventmer-redirects` como **Root Directory** e "Other" como **Framework Preset**;
   3. faça um novo deploy.

   A partir daí, os links antigos (`/e/...`, `/ingresso/...`, `/checkin/...`) abrem o sistema novo.
7. Teste três links antigos que você tenha no e-mail ou no WhatsApp: a página do evento, um ingresso e a recepção.

## 3. Depois

- **30 dias de observação:** confira se alguém ainda usa os endereços antigos (Vercel → projeto → **Logs**).
- **Desligar o que é antigo:**
  - Render: apague o serviço `eventmer-api`;
  - Aiven: faça uma cópia final do banco, guarde no R2 (`mer-backups`) e só então desligue o serviço;
  - GitHub: arquive o repositório `cantemos` (**Settings → Archive this repository**).
- O projeto de redirecionamentos continua na Vercel, que é gratuita.
