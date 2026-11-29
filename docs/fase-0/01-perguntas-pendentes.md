# Fase 0 · 1. Perguntas pendentes

Atualizado em 29/11/2026. São 35 perguntas: 32 respondidas e 3 abertas, marcadas com ⏳. Os valores configurados a partir das respostas estão em [`10-dados-iniciais.md`](10-dados-iniciais.md).

Legenda: ✅ respondida · ⏳ aberta · 🆕 surgiu durante a Fase 0.

## Abertas

14. ⏳ **CNPJ e banco da chave Pix.** A chave informada é o CNPJ 32.074.447/0001-16, mas o número não passa na verificação dos dígitos da Receita: com os 12 primeiros dígitos, os dois últimos deveriam ser outros. Confira o CNPJ no cartão CNPJ da igreja e diga em qual banco a chave está cadastrada.
32. 🆕 ⏳ **Pix pelo Itaú.** Pergunte ao gerente PJ quanto custam a API Pix e a adesão ao Pix Automático, e o que é preciso para contratar. Precisa de resposta só antes da Fase 2.
35. 🆕 ⏳ **Pix sem intermediador.** O Mercado Pago confirma o pagamento sozinho, mas cobra de 0,49% a 0,99% por transação: até R$ 99 a cada R$ 10.000, mais que o dobro do custo fixo do sistema. O app pode gerar o QR na própria chave CNPJ, sem taxa, com a tesouraria confirmando pelo extrato até a Fase 2 automatizar ([ADR 0011](../adr/0011-pix-na-chave-cnpj.md)).
    **Padrão proposto:** contribuições pelo QR na chave CNPJ, sem intermediador; Mercado Pago só para ingresso de evento pago e cartão.

## A. Para destravar a Fase 0

1. ✅ **Acesso ao EVENTMER.** O repositório `cantemos` é público, e a leitura funcionou ([análise](08-analise-eventmer.md)).
2. ✅ **Templo:** Rua Clarinia, 35, Guaianases, São Paulo, SP, CEP 08460-010. O centro do raio do check-in é marcado no mapa do painel no marco M2, e o raio de 80 m é conferido no local.
3. ✅ **Domínio:** `estabelecendooreino.com`, com e-mail na Hostinger. Produção em `estabelecendooreino.com` e homologação em `hml.estabelecendooreino.com`.
4. ✅ **Comprovante obrigatório:** despesas a partir de R$ 100, valor ajustável.
5. ✅ **Membro afastado:** alerta após 3 domingos sem presença, prazo ajustável.

## B. Como a igreja funciona hoje

6. ✅ **Dados dos membros:** o cadastro começa do zero. A importação de planilha virou campanha de cadastro pelos próprios membros (F1-10).
7. ✅ **Situações de cadastro:** hoje tudo é manual. Proposta: visitante, frequentador, novo convertido, membro, afastado, transferido e falecido; batismo como exigência opcional, desligada.
8. ✅ **Domingo:** 8h Estudo Bíblico, 9h Café, 10h Culto.
9. ✅ **Pequenos grupos:** chamam-se MER HOME (Fellowship), nome que a interface usa no lugar de "célula".
10. ✅ **Ministérios:** MER KIDS (Infantil), SERMÃO (Assistência Social), JOVENS CONECTADOS (Jovens), MER TEENS (Adolescentes), DIACONIA (Serviços) e LOUVOR MER (Louvor).
11. ✅ **Kids:** de 10 a 20 crianças por culto. Proposta: turmas de 0 a 5 e de 6 a 11 anos, retirada por código no app e impressora opcional.
12. ✅ **Jornada:** não existe ainda. Proposta: a trilha "Conexão", de 7 etapas ([dados iniciais](10-dados-iniciais.md#trilha-conexão)).

## C. Financeiro

13. ✅ **Tesouraria:** planilha. Ela serve de base para o plano de contas na Fase 2.
15. ✅ **Exercício:** janeiro a dezembro. Proposta: relatório anual para a assembleia.
16. ✅ **Cartão:** só na Fase 2.

## D. Infraestrutura e contas

17. ✅ **VPS e DNS:** não há site no ar no domínio, então o endereço principal fica para o site público do sistema. Contratação da VPS, se ainda não feita, e DNS no começo do M1.
18. ✅ **Homologação:** na mesma VPS que a produção ([ADR 0005](../adr/0005-implantacao-na-vps.md)).
19. ✅ **E-mail do EVENTMER:** usava a API do Gmail; a decisão passou para a pergunta 31.
20. ✅ **Arquivos:** Cloudflare R2 ([ADR 0006](../adr/0006-arquivos-no-r2.md)).
21. ✅ **Teto de gasto:** sem valor fixo; vale o menor custo possível com qualidade. Serviço pago novo passa pela aprovação do pastor presidente.
22. ✅ **WhatsApp oficial (Fase 2):** a igreja vai contratar um número novo e criar a conta no Meta Business para a API oficial.
23. ✅ **YouTube:** [youtube.com/@EstabelecendooReino](https://www.youtube.com/@EstabelecendooReino).
31. ✅ **E-mail do sistema:** Hostinger Business Premium, enviando como o alias `nao-responda@`, com no máximo metade do limite diário da caixa ([ADR 0010](../adr/0010-email-transacional.md)).

## E. LGPD e identidade

24. ✅ **Encarregado (DPO):** pastor presidente Daniel de Barros Cavalcante. Proposta: contato público pelo alias `privacidade@estabelecendooreino.com`. Eu redijo o termo de uso e a política de privacidade, e um advogado revisa.
25. ✅ **Identidade visual:** logo recebido e reconstruído em vetor ([marca](../../design/marca/README.md)). Proposta: "MER" como nome no celular e a coroa como ícone, no lugar do "e" do EVENTMER.

## F. Escopo e decisões

26. ✅ **Next.js 16** no lugar do 14 ([ADR 0003](../adr/0003-nextjs-versao-atual.md)).
27. ✅ **Login com Apple na Fase 2** ([ADR 0004](../adr/0004-autenticacao.md)).
28. ✅ **Sem Coolify** ([ADR 0005](../adr/0005-implantacao-na-vps.md)).
29. ✅ **EVENTMER copiado para o módulo de Eventos** ([ADR 0007](../adr/0007-incorporacao-do-eventmer.md)).
30. ✅ **Próximo evento:** 19 de dezembro. A troca do EVENTMER para o sistema novo só acontece depois dele.
33. ✅ **Check-in em um toque:** vale dentro do raio e do horário do culto; a permanência mínima fica para o check-in automático da Fase 2.
34. ✅ **Itens sem fase:** carteirinha, ao vivo e planos de leitura na Fase 1; oração e campanhas na Fase 2.
