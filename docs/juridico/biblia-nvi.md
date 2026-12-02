# Bíblia no app: só NVI

Decisão de 02/12/2026: o app usa **somente a NVI** (Biblica). A NAA foi retirada do plano, porque a Sociedade Bíblica do Brasil não aparece nas licenças rápidas da YouVersion e o pedido direto tende a ser lento. O botão "Outra versão" continua abrindo a YouVersion para quem quiser ler em outra tradução.

## Como fica
- **Hoje:** o app mostra a referência (ex.: "João 3.16-21") e o botão "Ler na NVI", que abre a YouVersion.
- **Meta:** mostrar o texto da NVI dentro do app pela API da YouVersion Platform, se a licença da Biblica permitir.

## O que falta confirmar (conta da YouVersion Platform já criada em nome do MER)
1. Em Licensing → Biblica → "Bibles in License", ver se a **NVI em português** está na lista (a Biblica tem 69 Bíblias, com NIV, NIrV e outras).
2. Ler o "View Agreement" da Biblica: limites de versículos, crédito obrigatório, restrições de uso.
3. Só então aceitar o acordo, em nome da igreja, e registrar o aplicativo para receber a chave (Application Key). A chave fica no cofre da igreja e entra no servidor como variável de ambiente; nunca no código nem no chat.

## Se a NVI não estiver na lista
Enviar o pedido de termos à Biblica (biblica.com/permissions) e, se indicarem, à editora parceira no Brasil. Nesse meio tempo o botão "Ler na NVI" segue funcionando.

### Modelo de e-mail para a Biblica

**Assunto:** Pedido de licença para exibir trechos da NVI em aplicativo gratuito de igreja

Prezados,

Somos o Ministério Estabelecendo o Reino (MER), igreja evangélica em São Paulo, SP, Brasil (CNPJ 32.075.447/0001-16). Estamos lançando um aplicativo e um site para os membros e visitantes da nossa igreja, de uso gratuito e ministerial, sem anúncios e sem venda de conteúdo.

Gostaríamos de exibir trechos da Nova Versão Internacional em português (NVI) em planos de leitura bíblica e devocionais, com leitura online dentro do aplicativo, apenas para quem está logado, com indicação da versão e do aviso de direitos.

Poderiam informar: (1) se o uso é permitido pela licença rápida da YouVersion Platform ou se exige pedido formal; (2) as condições (valor, limite de versículos, crédito obrigatório); (3) quem responde pelo licenciamento no Brasil; (4) o prazo de resposta.

Em Cristo,
[nome de quem assina], pelo Ministério Estabelecendo o Reino
contato@estabelecendooreino.com
