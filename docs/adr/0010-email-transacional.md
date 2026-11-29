# 0010. E-mail pela Hostinger, com o SES como plano B

Status: Aceito (pergunta 31) · Data: 2026-11-29

## Contexto

O EVENTMER envia pela API do Gmail, com limite de cerca de 500 e-mails por dia e um token OAuth que exige manutenção. A igreja já tem o domínio `estabelecendooreino.com` com e-mail no Hostinger Business Premium (`contato@`) e pode criar alias.

No Business Premium, a Hostinger permite 3.000 envios por dia por caixa, numa janela móvel de 24 h, com até 100 destinatários por mensagem ([pesquisa](../fase-0/09-pesquisas.md#e-mail-da-hostinger)). Um alias não é uma caixa separada: ele envia pela caixa a que pertence e divide o limite dela.

O sistema deve enviar cerca de 5.000 e-mails por mês, uns 170 por dia em média, com picos de 270 quando um aviso vai para a igreja toda. O login sem senha ([ADR 0004](0004-autenticacao.md)) torna o e-mail um canal crítico.

## Decisão

- **Envio:** SMTP autenticado da Hostinger com a caixa `contato@`, nas portas 465 ou 587 (a porta 25 é bloqueada na VPS). O remetente é o alias `nao-responda@estabelecendooreino.com`, com `Reply-To: contato@estabelecendooreino.com`.
- **Teto do sistema:** no máximo 1.500 envios por dia, metade do limite, para não travar o uso normal da `contato@`.
- **Fila com prioridade no Celery:** códigos de login e ingressos saem na hora. Avisos em massa são espaçados para respeitar o teto.
- **Devoluções:** um filtro na caixa `contato@` move para a pasta "Devoluções" as mensagens de devolução endereçadas a `nao-responda@`. O worker lê só essa pasta, por IMAP, a cada hora, e marca os endereços que voltaram.
- **Adaptador `EmailSender`:** SMTP e Amazon SES implementados desde o início. Trocar de um para o outro é uma variável de ambiente.
- **DNS:** conferir o SPF e o DKIM que a Hostinger configura e acrescentar um registro DMARC, se ainda não existir.
- **Homologação:** envia só para uma lista de endereços de teste, para não gastar o limite da produção.
- **Primeira verificação no M1:** confirmar que o SMTP aceita o alias como remetente. Se não aceitar, o remetente passa a ser a própria `contato@`.
- **Quando passar para o SES:** se o envio do sistema passar do teto de 1.500 por dia por uma semana, ou se as devoluções precisarem de rastreio fino.

## Consequências

- Nenhuma conta nova e nenhum custo adicional.
- A senha da `contato@` fica guardada nos segredos da VPS. Quem invadir a VPS alcança a caixa principal da igreja. Mitigação: senha exclusiva e forte, verificação em duas etapas no painel da Hostinger e troca imediata da senha em qualquer incidente. Se a igreja preferir isolar a caixa principal, a saída é uma caixa separada para o sistema ou o SES.
- Passar para o SES depois exige uma conta na AWS e registros DKIM no DNS, sem mudar código. O SES custa cerca de US$ 0,10 a cada mil e-mails.
