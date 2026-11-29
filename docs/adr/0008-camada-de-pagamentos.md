# 0008. Camada de provedores de pagamento

Status: Aceito · Data: 2026-11-28

## Contexto

A igreja tem contas no Mercado Pago, no PagSeguro (PagBank) e no Itaú. O prompt pede começar pelo Mercado Pago e usar o Itaú na conciliação. A pesquisa da Fase 0 ([detalhes](../fase-0/09-pesquisas.md#pix-automático)) achou Pix Automático por API confirmado só no Itaú; para o Mercado Pago e o PagBank não encontrei confirmação.

## Decisão

- Interface única `PaymentProvider` com `create_pix_charge`, `create_card_charge`, `create_recurring_authorization`, `cancel`, `refund` e `parse_webhook`. Cada provedor é um adaptador.
- **Fase 1:** Pix com QR dinâmico pelo Mercado Pago, confirmado por webhook com verificação de assinatura. Se o [ADR 0011](0011-pix-na-chave-cnpj.md) for aceito, as contribuições usam o QR na chave CNPJ, sem intermediador, e o Mercado Pago fica só para ingresso de evento pago.
- **Fase 2:** cartão pelo Mercado Pago, PagBank como segundo provedor, conciliação Itaú por OFX ou API e Pix Automático pelo provedor que o oferecer por API. Hoje o candidato é o Itaú (pergunta 32).
- Toda cobrança nasce como `payment_intent` no nosso banco e só vira lançamento financeiro quando o webhook confirma. O webhook é idempotente pela chave do provedor.
- Nenhum dado de cartão passa pelo nosso servidor: o cartão é tokenizado no navegador pelo SDK do provedor.

## Consequências

- Trocar de provedor ou somar outro é um adaptador novo, sem tocar no financeiro.
- Se o Itaú for o provedor do Pix Automático, o dízimo recorrente cai direto na conta principal, sem passar por intermediador.
- A comparação de taxas da pesquisa veio de fontes secundárias; os valores reais precisam ser confirmados no painel de cada conta antes da Fase 2.
