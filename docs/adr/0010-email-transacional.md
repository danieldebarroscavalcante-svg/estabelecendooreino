# 0010. Amazon SES para e-mail

Status: Proposto (pergunta 31) · Data: 2026-11-28

## Contexto

O EVENTMER envia e-mails pela API do Gmail, porque o Render gratuito bloqueia SMTP. O Gmail tem limite de cerca de 500 e-mails por dia e um token OAuth que precisa de manutenção. O sistema novo envia códigos de login, ingressos, lembretes de escala, alertas de consolidação e comunicados para até 270 pessoas, o que aperta esse limite. O login sem senha ([ADR 0004](0004-autenticacao.md)) torna o e-mail um canal crítico.

## Decisão

- Amazon SES na região `sa-east-1` (São Paulo), enviando do domínio da igreja com SPF, DKIM e DMARC configurados.
- Fila de envio no Celery, com novas tentativas e registro de entrega, devolução e reclamação pelos eventos do SES.
- Um adaptador `EmailSender`, para trocar de provedor sem mudar o resto do sistema.

## Consequências

- Exige uma conta na AWS, o domínio próprio (pergunta 3) e um pedido para sair do modo sandbox do SES.
- O custo é baixo, perto de US$ 0,10 a cada mil e-mails ([custo](../fase-0/07-custo-mensal.md)).
- Enquanto o domínio não existir, a homologação pode enviar pela API do Gmail que o EVENTMER já usa.
