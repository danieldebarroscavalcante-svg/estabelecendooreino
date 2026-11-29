# Fase 0 · Pesquisas

Consultado em 28/11/2026. Os achados vêm de resultados de busca. A rede desta sessão bloqueou a abertura das páginas do Itaú, do API.Bible e da Biblica, então trate tudo aqui como indicação a confirmar com cada empresa, não como cotação.

## Pix Automático

O Pix Automático é a recorrência regulada pelo Banco Central: o membro autoriza uma vez e o débito acontece todo mês. Quem recebe precisa de um provedor que ofereça a funcionalidade por API ([guia do Banco Central](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/automatico/guia_pix_automatico.pdf)).

| Provedor | Pix Automático por API | O que a busca mostrou |
|---|---|---|
| Itaú | Sim, segundo o banco | Páginas do Itaú Empresas dizem que a oferta é para empresas recebedoras que usam API ou CNAB, com adesão por QR Code e conciliação ([Itaú Empresas](https://www.itau.com.br/empresas/pix/pix-automatico), [Itaú BBA](https://www.itau.com.br/itaubba-pt/pix/pix-automatico)) |
| Mercado Pago | Não confirmado | A documentação encontrada trata de recorrência no cartão (assinaturas), não de Pix Automático ([pagamentos recorrentes](https://www.mercadopago.com.br/developers/pt/docs/automatic-payments-orders/process-recurring-payments)) |
| PagBank (PagSeguro) | Não confirmado | Nenhuma documentação encontrada |
| Asaas e Efí (a igreja não tem conta) | Sim | Documentação pública da API ([Asaas](https://docs.asaas.com/docs/pix-automatico), [Efí](https://dev.efipay.com.br/en/docs/api-pix/pix-automatico/)) |

**Recomendação:** Pix com QR dinâmico pelo Mercado Pago na Fase 1, como está no prompt. Para o Pix Automático na Fase 2, o Itaú é o candidato natural, porque a igreja já tem conta e o dinheiro cai direto na conta principal. Falta a resposta do gerente PJ sobre custo e requisitos (pergunta 32). O Asaas fica como alternativa se o Itaú não servir.

## Taxas de Pix e cartão

As fontes são secundárias e se contradizem. Os bancos podem cobrar tarifa de Pix de pessoa jurídica, e o valor fica a critério de cada instituição ([Stone](https://conteudo.stone.com.br/tarifa-do-pix/), [blog do Mercado Pago](https://www.mercadopago.com.br/blog/evitar-cobranca-taxa-pix)).

| Provedor | Pix | Cartão de crédito | Fonte |
|---|---|---|---|
| Mercado Pago | 0,49% a 0,99% por transação | a partir de 3,99% (link de pagamento) | [Calculadora de Taxas](https://www.calculadoradetaxas.com.br/mercado-pago), [Diário do Pará](https://diariodopara.com.br/seu-bolso/pix-taxado-conheca-as-regras) |
| PagBank | até 1,89% (dado de janeiro de 2024) | não encontrado | [Nuvemshop](https://www.nuvemshop.com.br/blog/pix-pessoa-juridica/) |
| Itaú (API Pix) | tarifa por pacote ou por transação, a negociar | não se aplica | pergunta 32 |

Para ter uma ideia da ordem de grandeza: a cada R$ 10.000 recebidos por Pix, 0,99% custa R$ 99. **Próximo passo:** a tesouraria confere a taxa real no painel do Mercado Pago e do PagBank e pede a proposta do Itaú. Os números entram no ADR de pagamentos antes da Fase 2.

## Bíblia NAA e NVI

| Versão | Detentor | O que a busca mostrou |
|---|---|---|
| NAA | Sociedade Bíblica do Brasil (SBB) | Nenhum termo público para uso em app ou API. Apps que trazem a NAA citam cessão direta da SBB ([exemplo](https://apps.apple.com/BR/app/id1387260145)) |
| NVI | Biblica | O API.Bible diz que não oferece licença comercial expressa para a NVI em inglês, a NIV, e encaminha à Biblica ([API.Bible](https://care.api.bible/article/394-commercial-licensing-for-the-niv)). Para uso fora das regras gratuitas, a Biblica exige pedido formal ([formulário](https://www.biblica.com/permissions/)) |

O API.Bible considera não comercial o app sem anúncios, assinaturas, compras ou receita ([licenciamento](https://care.api.bible/article/369-understanding-api-bible-licensing)). Um app de igreja que recebe dízimo pode não se encaixar nisso, e só o detentor dos direitos pode dizer.

**Recomendação para a Fase 1:** o app não embarca o texto das duas versões. Planos de leitura e devocionais mostram a referência (por exemplo, "João 3.16-21") e um botão que abre o trecho na NAA ou na NVI no app da Bíblia da YouVersion, que já tem as duas licenciadas ([NVI na YouVersion](https://www.bible.com/pt/versions/129-nvi-nova-vers%C3%A3o-internacional-portugu%C3%AAs)). Isso não exige licença.

Sobre a "Almeida em domínio público" citada no prompt: as Almeidas usadas hoje (ARA, ARC, NAA) são revisões com direitos da SBB. Em domínio público ficam edições antigas, então a escolha exige conferir a licença de cada texto antes de embarcar.

**Próximo passo:** um e-mail da igreja à SBB e à Biblica pedindo os termos para app e API, com o porte da igreja (270 pessoas) e o uso sem fins lucrativos. Posso redigir esse e-mail.

## E-mail da Hostinger

Pesquisado em 29/11/2026. Segundo a central de ajuda da Hostinger, o limite de envio é por caixa de e-mail, não por domínio, e conta numa janela móvel de 24 h ([limites do Hostinger Email](https://support.hostinger.com/en/articles/4625828-parameters-and-limits-of-hostinger-email)):

| Plano | Envios por dia, por caixa |
|---|---|
| E-mail gratuito | cerca de 300 (outra fonte cita 100) |
| Business Starter | 1.000 |
| Business Premium | 3.000 |
| Período de teste de 30 dias | 100 |

Cada mensagem aceita até 100 destinatários. A Hostinger avisa que os limites podem mudar sem aviso; confira no painel. Na VPS, a porta 25 é bloqueada, então o envio usa as portas 465 ou 587 ([porta 25 na VPS](https://www.hostinger.com/support/7854530-is-smtp-port-25-blocked-on-vps/)).

A igreja tem o Business Premium. Um alias envia pela caixa a que pertence, então divide os 3.000 envios diários dela. O sistema deve enviar uns 170 e-mails por dia em média e 270 num aviso geral, bem abaixo do teto de 1.500 que o [ADR 0010](../adr/0010-email-transacional.md) reserva para ele.

## VPS Hostinger KVM 2

Cerca de R$ 42,99 por mês no plano de 24 meses (R$ 1.031,76 pagos à vista), com renovação a R$ 77,99 por mês, segundo comparativo de 17/11/2026 ([Hora de Codar](https://horadecodar.com.br/valor-vps/)). O preço muda com as promoções; confira no site da Hostinger na hora da compra.

## Push no iPhone

O push pela web no iPhone só funciona a partir do iOS 16.4 e com o app instalado na tela inicial. A tela de boas-vindas do PWA precisa ensinar o passo "Compartilhar → Adicionar à Tela de Início" antes de pedir permissão de notificação.
