# Contas da Cloudflare e do GitHub

Passo a passo para quem não é técnico. Leva cerca de 20 minutos para a Cloudflare e 30 para o GitHub. **Nunca envie senhas, chaves ou tokens por chat, e-mail ou WhatsApp**: guarde num gerenciador de senhas e passe direto a quem fará a instalação.

## Cloudflare (R2)

O R2 guarda os arquivos do sistema e os backups do banco, fora da VPS ([ADR 0006](../adr/0006-arquivos-no-r2.md)). Até 10 GB é gratuito.

1. **Criar a conta.** Em dash.cloudflare.com/sign-up, use `contato@estabelecendooreino.com` (não um e-mail pessoal, para a conta ficar com a igreja) e uma senha forte. Confirme o e-mail que chegar.
2. **Ativar a verificação em duas etapas.** Ícone de perfil (canto superior direito) → *Profile* → *Authentication* → *Two-Factor Authentication* → ativar com o mesmo app autenticador do sistema. Guarde os códigos de recuperação.
3. **Ativar o R2.** No menu lateral, *R2 Object Storage* → *Purchase R2* (ou *Get started*). A Cloudflare pede um cartão mesmo no plano gratuito; nada é cobrado abaixo de 10 GB e dos limites de operações.
4. **Criar os dois buckets.** *R2 Object Storage* → *Create bucket*:
   - `mer-backups`, localização *Automatic*;
   - `mer-arquivos`, localização *Automatic*.
   Deixe os dois privados (é o padrão; não ative *Public access*).
5. **Apagar backups com mais de 30 dias.** Abra `mer-backups` → *Settings* → *Object lifecycle rules* → *Add rule*: nome `apagar-30-dias`, aplicar a todos os objetos, *Delete objects* após **30 dias** → salvar.
6. **Criar a chave de acesso dos backups.** *R2 Object Storage* → *Manage API tokens* (ou *API* → *Manage API tokens*) → *Create API token*:
   - nome: `mer-backups`;
   - permissão: **Object Read & Write**;
   - escopo: **Apply to specific buckets only** → `mer-backups`;
   - validade: sem expiração.
   Ao criar, a tela mostra **uma única vez**: *Access Key ID*, *Secret Access Key* e o endpoint `https://<número-da-conta>.r2.cloudflarestorage.com`. Copie os três para o gerenciador de senhas. Eles vão no arquivo `backup.env` da VPS ([implantação, passo 7](implantacao.md#7-backups)).
7. **A chave dos arquivos** (`mer-arquivos`) não precisa ser criada agora: os uploads de arquivos chegam no M2 e no M6, e eu aviso quando for a hora.

Não é preciso mudar o DNS para a Cloudflare: o domínio continua na Hostinger.

## GitHub

O deploy automático entra na VPS por SSH e precisa de dois ambientes e de quatro segredos. Os nomes têm que ser exatamente estes, porque o workflow usa esses nomes.

### 1. Chave SSH só para o deploy

No seu computador (Terminal no Mac ou Linux; PowerShell no Windows):

```bash
ssh-keygen -t ed25519 -C deploy-mer -f mer-deploy -N ""
```

Isso cria dois arquivos: `mer-deploy` (chave privada, vai para o GitHub) e `mer-deploy.pub` (chave pública, vai para a VPS).

Na VPS, depois de criar o usuário `deploy` ([implantação, passo 3](implantacao.md#3-servidor)), cole o conteúdo de `mer-deploy.pub` em `/home/deploy/.ssh/authorized_keys`.

Ainda no seu computador, gere a impressão digital da VPS:

```bash
ssh-keyscan -t ed25519 <IP-da-VPS>
```

### 2. Ambientes

No repositório `estabelecendooreino`: **Settings** → **Environments** → **New environment**.

| Nome | Configuração |
|---|---|
| `homologacao` | *Deployment branches and tags* → *Selected branches and tags* → adicionar a branch `main`. Sem aprovadores |
| `producao` | Marcar **Required reviewers** e adicionar você (o deploy da produção espera o seu clique em *Approve*). *Deployment branches and tags* → *Selected branches and tags* → adicionar a regra de **tag** `v*` |

### 3. Segredos e variável

**Settings** → **Secrets and variables** → **Actions**.

Aba *Secrets* → **New repository secret**, um por vez:

| Nome | Valor |
|---|---|
| `VPS_HOST` | IP da VPS (painel da Hostinger) |
| `VPS_USER` | `deploy` |
| `VPS_SSH_KEY` | Todo o conteúdo do arquivo `mer-deploy`, da linha `-----BEGIN` até `-----END` |
| `VPS_KNOWN_HOSTS` | A linha que o `ssh-keyscan` mostrou |

Aba *Variables* → **New repository variable**: `GOOGLE_LOGIN` = `false` (troque para `true` quando o login com Google estiver configurado).

Depois de cadastrar, apague o arquivo `mer-deploy` do computador ou guarde-o no gerenciador de senhas.

### 4. Proteger a branch principal

**Settings** → **Rules** → **Rulesets** → **New ruleset** → **New branch ruleset**:

- nome: `main protegida`; *Enforcement status*: **Active**;
- *Target branches* → *Add target* → *Include default branch*;
- marcar **Restrict deletions** e **Block force pushes**;
- marcar **Require a pull request before merging**;
- marcar **Require status checks to pass** → adicionar `Backend (lint, testes, migrations)` e `Web (lint, tipos, contraste, build)` (os nomes aparecem depois da primeira execução do CI).

### 5. Imagens na VPS

O deploy publica as imagens no GitHub Container Registry. Como o repositório é privado, a VPS precisa de permissão para baixá-las:

1. github.com → foto do perfil → **Settings** → **Developer settings** → **Personal access tokens** → **Tokens (classic)** → **Generate new token (classic)**.
2. Nome `mer-vps-leitura`, sem expiração, só o escopo **read:packages**.
3. Na VPS, como `deploy`: `docker login ghcr.io -u <seu-usuario-do-github>` e cole o token como senha.

### 6. Primeira publicação

O deploy roda quando algo entra na branch `main`. Hoje o trabalho está na branch `claude/vigilant-edison-tkyi98`; quando a VPS estiver pronta, eu abro o pull request para a `main` a seu pedido e, depois do merge, a homologação sobe sozinha.
