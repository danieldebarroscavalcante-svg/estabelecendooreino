# Plano para colocar a produção no ar

Complementa o [guia de implantação](implantacao.md) e o [roteiro do EVENTMER](migracao-eventmer.md). Estado em 02/12/2026: homologação funcionando (com backup, restauração testada, e-mail e NVI no app). A produção ainda não existe.

## Ordem

| Fase | Quando | O que | Quem |
|---|---|---|---|
| A. Antes de tudo | agora | Fechar os itens abaixo | igreja e desenvolvimento |
| B. Subir a produção | antes de 19/12, sem trocar o endereço principal | Variáveis, deploy da tag `v0.1.0`, administrador, 2FA | desenvolvimento, com a igreja |
| C. Ensaio geral | logo depois | Pix de R$ 1, backup e restauração, e-mail, NVI, testes com líderes | igreja |
| D. Evento de 19/12 | 19/12 | Continua no EVENTMER, sem mudar nada | igreja |
| E. Virada | depois de 19/12 | Troca do EVENTMER, redirecionamentos, DNS final | desenvolvimento, com a igreja |
| F. Depois | semanas seguintes | DMARC `p=quarantine`, restauração mensal, treino dos líderes | igreja |

## A. Fechar antes de subir
- [ ] PR da política de privacidade v5 mesclado, com o ok do advogado. Os textos legais não podem ter o aviso de rascunho (a produção se recusa a subir).
- [ ] Documentos de LGPD assinados: indicação do encarregado, RIPD, teste de legítimo interesse.
- [ ] DPAs da Hostinger e da Cloudflare guardados em PDF; resposta do advogado sobre as cláusulas da ANPD na Cloudflare.
- [ ] Segundo backup conferido no R2 (`hml/`).
- [x] Endereço da produção: `app.estabelecendooreino.com` (ver "Endereço principal").
- [ ] Chave do R2 para `mer-arquivos` e envio de arquivos ligados (logo e banner de eventos, áudio, esboço).
- [ ] Tabela de acesso conferida: quem recebe quais papéis na produção (pastor presidente, secretaria, tesouraria, líderes).

## B. Subir a produção
1. Pasta `/srv/mer/prod` com `.env`, `app.env` e `backup.env`, segredos novos e diferentes da homologação (`openssl rand -base64 32`), `chmod 600`.
2. `MER_ENVIRONMENT=production`, `MER_PUBLIC_URL=https://app.estabelecendooreino.com`, sem `MER_EMAIL_ALLOWLIST` (em produção os e-mails vão para todos).
3. **Guardar fora da VPS**, com o pastor presidente: a `MER_FIELD_ENCRYPTION_KEY` de produção e a chave privada dos backups. Sem elas, notas pastorais e backups ficam ilegíveis.
4. Tag `v0.1.0` no GitHub, aprovação do pastor presidente no ambiente `producao`, deploy.
5. `bootstrap-admin` do pastor presidente, depois ativar o 2FA.
6. Conferir o texto legal publicado (termo v2, política v5) e o aceite.
7. Chave da NVI na produção: a mesma do app registrado ou um app novo com o endereço de produção; só depois "Tornar ao vivo" na YouVersion.

## C. Ensaio geral
- [ ] Pix de R$ 1,00 pelo app, pago pelo banco, confirmado na tesouraria, comprovante recebido.
- [ ] Backup de produção rodando à noite (cron com `prod`), um arquivo novo por dia no R2; restauração de teste na homologação.
- [ ] E-mail: código de entrada, recibo e aviso chegam na caixa de entrada, não no spam.
- [ ] Login com Google, se for usado.
- [ ] Monitor de disponibilidade (UptimeRobot) em `/api/v1/health/db`.
- [ ] Treino de 30 minutos com os líderes e assinatura do compromisso de confidencialidade antes de liberar acessos.
- [ ] Notas pastorais: criar uma nota de teste e conferir que só pastores a veem.

## Endereço principal
**Decidido em 02/12/2026:** a produção sobe em `app.estabelecendooreino.com`. O site de hoje em `estabelecendooreino.com` e `www` não muda até a virada.

Na fase B:
1. DNS: registro A `app` apontando para o IP da VPS (não mexer em `@` nem `www`).
2. `MER_PUBLIC_URL=https://app.estabelecendooreino.com` no `app.env` de produção. Os links de e-mail, ingressos e o login com Google usam esse endereço.
3. Google: acrescentar `https://app.estabelecendooreino.com/api/v1/auth/google/callback` nos URIs de redirecionamento, se o login com Google for usado.
4. YouVersion: o app de produção usa esse endereço.

Na virada (fase E):
1. Apontar `@` e `www` para a VPS e trocar o bloco do Caddy (instruções no `infra/caddy/Caddyfile`).
2. `MER_PUBLIC_URL=https://estabelecendooreino.com` e reiniciar API e worker.
3. `app.estabelecendooreino.com` passa a redirecionar para o endereço principal, então links já enviados continuam abrindo.
4. Só então os redirecionamentos da Vercel do EVENTMER (que apontam para `estabelecendooreino.com`).

## E. Virada do EVENTMER
Seguir o [roteiro](migracao-eventmer.md): ensaio na homologação sem "PROBLEMA", eventos fechados, `QR_SECRET` copiado, comando com `--commit`, redirecionamentos na Vercel, três links antigos testados.

## Datas
- **19/12/2026:** evento no EVENTMER (não mexer).
- **27/12/2026:** renovação da VPS.
