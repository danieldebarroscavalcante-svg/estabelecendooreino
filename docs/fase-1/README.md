# Fase 1 · Acompanhamento

O marco M1 (fundação) foi aprovado em 29/11/2026. O M2 está em andamento. A homologação está no ar desde 30/11/2026 em https://hml.estabelecendooreino.com, publicada pelo deploy automático da branch `main`. O pastor presidente foi criado e entrou com código por e-mail e verificação em duas etapas.

## M1 · Fundação

| História | Situação | Como foi verificado |
|---|---|---|
| F1-01 Ambientes, CI e backups | Homologação no ar; faltam os backups agendados na VPS | `docker compose up` subiu o ambiente completo com dados fictícios. CI e deploy escritos e validados como YAML. Backup e restauração testados de ponta a ponta com pasta local no lugar do R2 ([registro](../operacao/restauracoes.md)) |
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

## Para publicar a homologação

O guia completo está em [`docs/operacao/implantacao.md`](../operacao/implantacao.md). A igreja precisa providenciar:

1. ✅ VPS KVM 2 (30/11/2026): Ubuntu 26.04, Docker, usuário `deploy`, firewall e Caddy. DNS de `@`, `www` e `hml` apontando para ela.
2. ✅ Cloudflare R2 (29/11/2026): conta criada, bucket `mer-backups` com regra de apagar após 30 dias e chave de acesso só de leitura e gravação nele. Falta confirmar o bucket `mer-arquivos`, necessário só no M2.
3. Criar o alias `nao-responda@estabelecendooreino.com` na caixa `contato@`.
4. Opcional: credencial do login com Google.
5. GitHub ([passo a passo](../operacao/contas.md#github)): ✅ ambientes `homologacao` (só a `main`) e `producao` (aprovação do pastor presidente, só tags `v*`). ✅ Os quatro segredos, a branch `main` como padrão e a regra `main protegida` (30/11/2026): só entra por pull request com os dois checks do CI verdes; sem apagar nem forçar push.
6. Antes da produção: revisão do termo de uso e da política de privacidade por um advogado. Hoje eles são rascunho, e a produção se recusa a subir com rascunho.

## Próximo marco

M2 · Pessoas e cultos: cadastro de pessoas, campanha de cadastro, famílias, linha do tempo, "sou visitante", agenda de domingo, presença por QR, check-in em um toque, contagem de público e carteirinha ([backlog](../fase-0/06-backlog.md#m2--pessoas-e-cultos)).
