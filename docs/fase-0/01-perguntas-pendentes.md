# Fase 0 · 1. Perguntas pendentes

Atualizado em 29/11/2026. Todos os padrões propostos foram aprovados. Restam 16 perguntas abertas, marcadas com ⏳, três delas novas. Nenhuma impede os demais artefatos da Fase 0, que usam marcadores no lugar das respostas.

Legenda: ✅ respondida · ⏳ aberta · 🆕 nova, surgiu na leitura do EVENTMER ou na pesquisa.

## A. Para destravar a Fase 0

1. ✅ **Acesso ao EVENTMER.** O repositório `cantemos` é público, e a leitura funcionou. A análise está em [`08-analise-eventmer.md`](08-analise-eventmer.md).
2. ✅ **Templo:** Rua Clarinia, 35, Guaianases, São Paulo, SP, CEP 08460-010. É o endereço da `site` "Sede". O centro do raio do check-in é marcado no mapa do painel no marco M2. O raio de 80 m é conferido no local, porque a precisão do GPS varia em área urbana densa.
3. ✅ **Domínio:** `estabelecendooreino.com`, com e-mail na Hostinger (`contato@estabelecendooreino.com`), que continua funcionando como está. A produção fica em `estabelecendooreino.com` (site, app e painel) e a homologação em `hml.estabelecendooreino.com`.
4. ✅ **Comprovante obrigatório:** despesas a partir de R$ 100, valor ajustável pela tesouraria.
5. ✅ **Membro afastado:** alerta após 3 semanas sem presença em culto e em célula, prazo ajustável.

## B. Como a igreja funciona hoje

6. ⏳ **Dados atuais dos membros.** Onde estão hoje os dados das cerca de 90 pessoas: planilha, outro sistema ou papel? Se for planilha, mande só os nomes das colunas (sem dados reais).
7. ⏳ **Situações de cadastro.** Quais a igreja usa (visitante, congregado, novo convertido, membro, afastado, transferido, falecido)? A membresia exige batismo?
8. ⏳ **Cultos fixos.** Quais os dias e horários?
9. ✅ **Células:** o modelo nasce com a hierarquia completa (rede, supervisão, célula), e as telas mostram só os níveis em uso. Ainda é útil saber quantas células existem hoje.
10. ⏳ **Ministérios e departamentos.** Quais os nomes dos atuais?
11. ⏳ **Kids.** Quantas crianças vêm por culto, quais as faixas etárias das salas e já existe impressora de etiquetas?
12. ✅ **Consolidação:** primeiro contato em até 48 h; sem contato, o caso sobe para o líder em 72 h e para o pastor em 5 dias. Ainda é útil saber se a igreja já tem uma trilha definida.

## C. Financeiro

13. ⏳ **Tesouraria hoje.** Planilha, sistema ou contador externo? Qual formato de exportação o contador aceita, e há plano de contas a seguir?
14. ⏳ **Conta de recebimento.** Em qual instituição está a chave Pix (CNPJ) onde cai o dízimo hoje? A conta do Itaú é a principal?
15. ⏳ **Prestação de contas.** O exercício segue o ano civil? Com que frequência o estatuto exige assembleia?
16. ✅ **Cartão:** só Pix na Fase 1 e cartão na Fase 2.
32. 🆕 ⏳ **Pix pelo Itaú.** Dos três provedores da igreja, o Itaú é o único com Pix Automático por API confirmado em página oficial ([detalhes](09-pesquisas.md#pix-automático)). Pergunte ao gerente PJ quanto custam a API Pix (cobrança com QR dinâmico) e a adesão ao Pix Automático, e o que é preciso para contratar.

## D. Infraestrutura e contas

17. ✅ **VPS e DNS:** não há site no ar no domínio, então o endereço principal fica livre para o site público do sistema. No começo do marco M1 entram a contratação da KVM 2, se ainda não estiver feita, e os registros de DNS que apontam o domínio para a VPS.
18. ✅ **Homologação:** na mesma VPS que a produção, com limites de memória; o desenvolvimento roda local ([ADR 0005](../adr/0005-implantacao-na-vps.md)).
19. ✅ **E-mail:** a regra aprovada era manter o serviço do EVENTMER se ele usasse SES ou Resend. Ele usa a API do Gmail, então a decisão passou para a pergunta 31.
31. ✅ **E-mail do sistema:** a igreja tem o Hostinger Business Premium (3.000 envios por dia por caixa) e pode criar alias. O sistema envia como `nao-responda@estabelecendooreino.com`, um alias da `contato@`, com as respostas indo para `contato@`. O alias divide o limite da caixa, e o sistema usa no máximo metade dele ([ADR 0010](../adr/0010-email-transacional.md)).
20. ✅ **Arquivos:** Cloudflare R2 ([ADR 0006](../adr/0006-arquivos-no-r2.md)). É preciso criar uma conta na Cloudflare.
21. ⏳ **Teto de gasto mensal** com serviços, fora a VPS. A estimativa está em [`07-custo-mensal.md`](07-custo-mensal.md).
22. ⏳ **WhatsApp oficial (Fase 2).** A igreja tem conta no Meta Business e um número que possa ficar dedicado à API?
23. ⏳ **YouTube.** Qual o link do canal?

## E. LGPD e identidade

24. ✅ **Textos legais:** eu redijo o termo de uso e a política de privacidade, e um advogado revisa antes da produção. Falta dizer quem será o encarregado (DPO).
25. ⏳ **Identidade visual.** Logo em vetor (SVG ou PDF) e nome do app na tela inicial do celular. O EVENTMER usa um "e" laranja como ícone; ele vale para o sistema todo?

## F. Mudanças no prompt

26. ✅ **Next.js 16** no lugar do 14 ([ADR 0003](../adr/0003-nextjs-versao-atual.md)).
27. ✅ **Login com Apple na Fase 2** ([ADR 0004](../adr/0004-autenticacao.md)).
28. ✅ **Sem Coolify:** Docker Compose, Caddy e GitHub Actions ([ADR 0005](../adr/0005-implantacao-na-vps.md)).
29. ✅ **EVENTMER copiado para o módulo de Eventos**, e o `cantemos` arquivado depois da troca ([ADR 0007](../adr/0007-incorporacao-do-eventmer.md)).
30. ⏳ **Troca do EVENTMER.** Os links públicos estão em `cantemos-frontend.vercel.app`, e o CANTEMOS 2026 já aconteceu em 19/11. Falta saber se há outro evento com inscrição aberta antes da troca.
33. 🆕 ⏳ **Permanência mínima no check-in em um toque.** O navegador não lê a localização com o app fechado, então o toque da Fase 1 não consegue medir os 15 minutos de permanência ([arquitetura](02-arquitetura.md#fluxo-check-in-em-um-toque-fase-1)).
    **Padrão proposto:** na Fase 1, o toque vale dentro do raio e da janela do culto; a permanência mínima só se aplica ao check-in automático da Fase 2.
34. 🆕 ⏳ **Itens sem fase.** A seção 9 do prompt não coloca oração, carteirinha, ao vivo, planos de leitura e campanhas em nenhuma fase.
    **Padrão proposto:** oração, carteirinha, ao vivo e planos de leitura na Fase 1, por serem baratos e de uso semanal; campanhas na Fase 2, com o financeiro ([backlog](06-backlog.md#itens-sem-fase-no-prompt)).
