# Implantação na VPS

Passo a passo para colocar homologação e produção no ar na VPS Hostinger KVM 2 ([ADR 0005](../adr/0005-implantacao-na-vps.md)). Faz-se uma vez; depois, todo deploy é automático pelo GitHub Actions.

O que a igreja precisa providenciar está marcado com **[igreja]**. O resto é técnico e pode ser feito por quem administra o servidor.

## 1. Contas e acessos

| Item | Onde | Para quê |
|---|---|---|
| **[igreja]** VPS KVM 2 com Ubuntu 24.04 | Painel da Hostinger | Servidor |
| **[igreja]** Conta na Cloudflare | cloudflare.com | Arquivos e backups no R2 ([ADR 0006](../adr/0006-arquivos-no-r2.md)) |
| **[igreja]** Senha da caixa `contato@` e alias `nao-responda@` | Painel de e-mail da Hostinger | Envio dos e-mails do sistema ([ADR 0010](../adr/0010-email-transacional.md)) |
| **[igreja]** Login com Google (opcional) | console.cloud.google.com → Credenciais → ID do cliente OAuth (aplicativo da Web) | Botão "Entrar com Google". URI de redirecionamento: `https://app.estabelecendooreino.com/api/v1/auth/google/callback` (e o mesmo com `app.` e `hml.`) |
| Acesso de administrador ao repositório no GitHub | github.com | Segredos e ambientes de deploy |

## 2. DNS

No painel da Hostinger, zona de `estabelecendooreino.com`:

| Tipo | Nome | Valor |
|---|---|---|
| A | `app` | IP da VPS (produção, endereço temporário) |
| A | `hml` | IP da VPS |
| A | `@` e `www` | **só na virada** (hoje continuam no site atual) |
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:contato@estabelecendooreino.com` |

Não mexa nos registros MX, SPF e DKIM que a Hostinger criou para o e-mail. Depois de algumas semanas sem problemas, troque o DMARC para `p=quarantine`.

## 3. Servidor

Como root, uma vez:

```bash
adduser --disabled-password --gecos "" deploy
```

```bash
curl -fsSL https://get.docker.com | sh
```

```bash
usermod -aG docker deploy
```

```bash
ufw allow OpenSSH && ufw allow 80,443/tcp && ufw allow 443/udp && ufw --force enable
```

```bash
apt-get install -y unattended-upgrades && dpkg-reconfigure -f noninteractive unattended-upgrades
```

Coloque a chave pública SSH do deploy em `/home/deploy/.ssh/authorized_keys` e desligue o login por senha (`PasswordAuthentication no` em `/etc/ssh/sshd_config`).

Pastas e rede do proxy:

```bash
mkdir -p /srv/mer/infra /srv/mer/prod /srv/mer/hml && chown -R deploy:deploy /srv/mer
```

```bash
docker network create edge
```

## 4. Variáveis de cada ambiente

Para `prod` e `hml`, copie os modelos de [`infra/env/`](../../infra/env/) para `/srv/mer/<ambiente>/`:

| Modelo | Destino | Observação |
|---|---|---|
| `compose.env.example` | `.env` | Na homologação: `ENV_NAME=hml` e os limites de memória menores do próprio modelo |
| `app.env.example` | `app.env` | Na homologação: `MER_ENVIRONMENT=homologation`, `MER_PUBLIC_URL=https://hml.estabelecendooreino.com` e `MER_EMAIL_ALLOWLIST` com os e-mails de teste |
| `backup.env.example` | `backup.env` | Igual nos dois, mudando só a pasta no bucket |

Gere cada segredo com `openssl rand -base64 32`, diferente em cada ambiente, e proteja os arquivos com `chmod 600`. A API se recusa a subir com os segredos de desenvolvimento.

**Confira os arquivos depois de colar.** O terminal do navegador da Hostinger pode inserir caracteres invisíveis ao colar texto; na homologação, isso trocou uma letra da `MER_EMAIL_ALLOWLIST` e os e-mails eram descartados. O comando abaixo lista só os nomes das linhas com algo fora do ASCII; o esperado é aparecer apenas `MER_EMAIL_FROM`, por causa do acento:

```bash
LC_ALL=C grep -naP '[^\x09\x20-\x7E]' /srv/mer/<ambiente>/app.env | cut -d= -f1
```

Para corrigir uma linha, apague e escreva de novo (`LC_ALL=C sed -i '/^NOME=/d'` e `echo 'NOME=valor' >> app.env`); o `sed` comum para no caractere inválido. Para ver o valor que o sistema enxerga: `docker compose -p mer-<ambiente> exec worker python -c "from app.core.config import get_settings; print(get_settings().allowlist)"`.

**Guarde fora da VPS**, com o pastor presidente: a `MER_FIELD_ENCRYPTION_KEY` de produção (sem ela, os dados criptografados ficam ilegíveis, [ADR 0009](../adr/0009-dados-sensiveis.md)) e a chave privada dos backups (passo 7).

Se o repositório for privado, a VPS precisa entrar no GitHub Container Registry com um token só de leitura de pacotes:

```bash
docker login ghcr.io -u <usuario-do-github>
```

## 5. GitHub

Em *Settings → Environments*, crie `homologacao` e `producao`. Em `producao`, marque *Required reviewers* com quem aprova a publicação.

Em *Settings → Secrets and variables → Actions*:

| Nome | Tipo | Valor |
|---|---|---|
| `VPS_HOST` | segredo | IP ou nome da VPS |
| `VPS_USER` | segredo | `deploy` |
| `VPS_SSH_KEY` | segredo | Chave privada SSH do usuário `deploy` |
| `VPS_KNOWN_HOSTS` | segredo | Saída de `ssh-keyscan <ip-da-vps>` |
| `GOOGLE_LOGIN` | variável | `true` se o login com Google estiver configurado |

## 6. Primeiro deploy

1. Faça merge na `main`. O workflow *Deploy* roda o CI, publica as imagens e sobe a homologação.
2. Suba o proxy, uma vez:

   ```bash
   docker compose -p mer-proxy -f /srv/mer/infra/caddy/compose.yml up -d
   ```

3. Crie o primeiro pastor presidente da homologação:

   ```bash
   cd /srv/mer/hml && docker compose -p mer-hml exec api python -m app.cli bootstrap-admin --email <email> --name "<nome>"
   ```

4. Abra `https://hml.estabelecendooreino.com`, entre com o e-mail e configure a verificação em duas etapas.
5. Produção (em `app.estabelecendooreino.com`): antes, publique os textos legais revisados pelo advogado; com rascunho, a produção não sobe. Depois, crie a tag `v0.1.0`, aprove no GitHub e rode o passo 3 em `/srv/mer/prod` com `-p mer-prod`.

## 7. Backups

1. No R2, crie o bucket `mer-backups` e uma regra de ciclo de vida que apaga objetos com mais de 30 dias.
2. Crie um token de API do R2 com leitura e escrita só nesse bucket, e preencha o `backup.env`.
3. Num computador pessoal, gere o par de chaves com `age-keygen -o mer-backup.key`. A chave pública (`age1…`) vai no `backup.env`; o arquivo `mer-backup.key` fica fora da VPS, com o pastor presidente.
4. No cron do usuário `deploy` (`crontab -e`):

   ```text
   15 3 * * * cd /srv/mer/prod && docker compose -p mer-prod --profile ferramentas run --rm backup >> /srv/mer/backup.log 2>&1
   ```

5. **Teste mensal de restauração**, na homologação, num banco temporário que é apagado ao final. Dados reais nunca ficam na homologação:

   ```bash
   cd /srv/mer/hml && docker compose -p mer-hml --profile ferramentas run --rm -v /caminho/mer-backup.key:/run/secrets/age.key:ro backup restore.sh prod/<arquivo>.dump.age
   ```

   Registre o resultado em [`restauracoes.md`](restauracoes.md).

## 8. Monitoramento

- Monitor de disponibilidade (o UptimeRobot já usado pelo EVENTMER) em `https://app.estabelecendooreino.com/api/v1/health/db`, a cada 5 minutos.
- Sentry (opcional): crie um projeto gratuito e preencha `MER_SENTRY_DSN`.

## Desenvolvimento local

```bash
docker compose up --build
```

Abre em `http://localhost:3000` com pessoas fictícias. Os códigos de acesso aparecem em `docker compose logs -f worker`. Para trabalhar com recarga automática, veja o [README](../../README.md).
