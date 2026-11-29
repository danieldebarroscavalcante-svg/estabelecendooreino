# 0011. Contribuições por Pix na chave CNPJ, sem intermediador

Status: Proposto (pergunta 35) · Data: 2026-11-29

## Contexto

Hoje o dízimo cai por Pix na chave CNPJ da igreja. O prompt pede começar pelo Mercado Pago, que confirma o pagamento sozinho por webhook, mas cobra de 0,49% a 0,99% por transação ([pesquisa](../fase-0/09-pesquisas.md#taxas-de-pix-e-cartão)). A cada R$ 10.000 recebidos, isso dá até R$ 99, mais que o dobro do custo fixo do sistema. A igreja pediu o menor custo possível com qualidade (pergunta 21).

Um QR de Pix estático pode ser gerado pelo próprio sistema, pelo padrão BR Code do Banco Central, com chave, valor e um identificador. Ele é pago direto na conta da igreja, sem intermediador. O que se perde é a confirmação automática.

## Decisão

- **Fase 1:** o app gera o QR estático e o copia e cola na chave CNPJ, com valor, fundo (dízimo, oferta) e um identificador único por contribuição. A contribuição fica "aguardando confirmação".
- **Confirmação na Fase 1:** a tesouraria vê a lista de contribuições aguardando, confere com o extrato do banco e confirma. Ao confirmar, o membro recebe o comprovante.
- **Fase 2:** a confirmação fica automática, pela API Pix do banco onde a chave está cadastrada (consulta de Pix recebidos pelo identificador) ou pelo extrato OFX, casando valor, data e identificador. A pergunta 32 diz se o Itaú serve para isso.
- **Mercado Pago:** fica para o que exige confirmação imediata, como ingresso de evento pago e cartão, pela camada de provedores do [ADR 0008](0008-camada-de-pagamentos.md).

## Consequências

- Nenhuma taxa de intermediador nas contribuições. O banco pode cobrar tarifa de recebimento de Pix de pessoa jurídica, conforme o pacote da conta; vale conferir.
- O membro não vê a confirmação na hora. A tela diz "recebemos sua contribuição; a tesouraria confirma em até 7 dias".
- A tesouraria ganha uma tarefa semanal de conferência até a Fase 2 automatizar.
- Nem todo app de banco repassa o identificador do QR estático ao extrato. Quando ele não vier, a conferência usa valor, data e nome de quem pagou.
- Depende do CNPJ e do banco da chave estarem corretos (pergunta 14).
