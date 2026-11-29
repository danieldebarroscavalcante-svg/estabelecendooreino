# 0010. E-mail pela Hostinger, com o SES como plano B

Status: Proposto (pergunta 31) · Data: 2026-11-29

## Contexto

O EVENTMER envia pela API do Gmail, com limite de cerca de 500 e-mails por dia e um token OAuth que exige manutenção. A igreja já tem o domínio `estabelecendooreino.com` com e-mail na Hostinger (`contato@`).

A Hostinger limita o envio por caixa, numa janela móvel de 24 h: cerca de 300 por dia no e-mail gratuito, 1.000 no Business Starter e 3.000 no Business Premium, com até 100 destinatários por mensagem ([pesquisa](../fase-0/09-pesquisas.md#e-mail-da-hostinger)).

O sistema deve enviar cerca de 5.000 e-mails por mês, uns 170 por dia em média, com picos de 270 quando um aviso vai para a igreja toda. O login sem senha ([ADR 0004](0004-autenticacao.md)) torna o e-mail um canal crítico.

## Decisão

- **Fase 1:** envio por SMTP autenticado da Hostinger, nas portas 465 ou 587 (a porta 25 é bloqueada na VPS). O remetente é uma caixa dedicada, `nao-responda@estabelecendooreino.com`, com `Reply-To: contato@estabelecendooreino.com`. A caixa `contato@` fica para a conversa com pessoas e não divide o limite; se não houver caixa extra, o sistema envia pela própria `contato@`.
- **Fila com prioridade no Celery:** códigos de login e ingressos saem na hora. Avisos em massa são espaçados para nunca passar de 70% do limite diário da caixa.
- **Adaptador `EmailSender`:** SMTP e Amazon SES implementados desde o início. Trocar de um para o outro é uma variável de ambiente.
- **DNS:** conferir o SPF e o DKIM que a Hostinger configura e acrescentar um registro DMARC, se ainda não existir.
- **Homologação:** envia só para uma lista de endereços de teste, para não gastar o limite da produção.
- **Quando passar para o SES:** se o plano for o gratuito, se o volume passar de 70% do limite por uma semana, ou se as devoluções precisarem de rastreio fino.

## Consequências

- Nenhuma conta nova e nenhum custo adicional na Fase 1, no plano Business.
- Sem os eventos de entrega do SES, as devoluções chegam como e-mail na caixa `nao-responda@`. O worker lê essa caixa por IMAP a cada hora e marca os endereços que voltaram.
- Passar para o SES depois exige uma conta na AWS e registros DKIM no DNS, sem mudar código. O SES custa cerca de US$ 0,10 a cada mil e-mails.
