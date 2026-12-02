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

## Leitura do acordo da Biblica (02/12/2026)
Documento interno. O acordo tem cláusula de confidencialidade: não publicar o texto nem as condições fora da igreja e do advogado.

Compatível com o nosso uso:
- Gratuito e sem royalties; exige uso não comercial (sem anúncios, assinatura ou cobrança). É o nosso caso.
- Texto buscado pela API da YouVersion, exibido online, sem baixar o livro.
- Sem IA para gerar conteúdo personalizado: não usamos.

Regras que o app precisa cumprir (ver nota técnica no backlog):
1. **No máximo 2 capítulos ou 25 versículos por vez** para cada pessoa (vale o maior). Passagens de planos que passem disso precisam ser divididas.
2. **Não guardar o texto no nosso banco.** Buscar na hora pela API. Ao fim do acordo é preciso destruir qualquer arquivo com o texto em 72 horas e retirar do ar.
3. **Não alterar o texto** e mostrar as **notas de rodapé** junto.
4. Mostrar em toda exibição o **aviso de direitos e de marca** (vindo da API) e um **link direto para a Biblica** com a palavra "Biblica".
5. **Estatísticas de uso:** a Biblica pode obter relatórios de uso pela API; não bloquear esse acesso.
6. Não usar o acesso à Bíblia para coletar dados pessoais. Os dados do cadastro seguem a política de privacidade; o trecho bíblico é buscado pelo servidor, sem repassar dados de quem lê.
7. **Novas versões do produto** (mudanças grandes) precisam ser comunicadas e aprovadas por escrito pela Biblica.

Pontos de atenção para o advogado:
- Lei aplicável do Colorado (EUA), com reunião, mediação e **arbitragem no Colorado**.
- **Indenização** (cada parte responde pelos danos causados à outra).
- Prazo de 2 anos, com renovação automática; a Biblica pode encerrar se o conteúdo não estiver no ar em 12 meses ou em caso de descumprimento (7 dias para corrigir).
- O acordo termina junto com o contrato da YouVersion (**SDK License**), que também precisa ser lido antes.
- Quem aceita declara ter poderes para vincular a igreja: deve ser o representante legal (pastor presidente).

## Como ficou no app (preparado, desligado)
- O servidor busca o trecho na API da YouVersion (NVI, id 129) só quando alguém clica em **Ler aqui**. O texto fica na memória por 10 minutos e não vai para o banco nem para arquivo.
- Trechos acima de 2 capítulos ou 25 versículos não aparecem (fica só o link). Referências que cruzam capítulo são divididas em duas chamadas.
- O aviso de direitos vem da própria API e aparece junto, com link para a Biblica. Sem o aviso, o texto não é mostrado.
- **Desligado por padrão.** Só liga quando o servidor tiver a variável `MER_YVP_APP_KEY`. Sem ela, nada muda: continuam os botões "Ler na NVI" e "Outra versão".
- A folha de estilos da Bíblia (`cdn.youversion.com`) só é carregada quando a pessoa abre o texto. A fonte Untitled Serif não é carregada (usa a fonte reserva).

## Para ligar (depois que o acordo for aceito)
1. Advogado lê o acordo da Biblica e você aceita em Licensing → Accept Selected (só a Biblica marcada).
2. Registrar o app em "Register your YVP App" e copiar a App Key para o cofre da igreja.
3. No servidor, colocar `MER_YVP_APP_KEY=<chave>` no arquivo de ambiente (hml primeiro) e reiniciar. Testar "Ler aqui" em um plano de leitura.
4. Conferir na tela: aviso de direitos, link da Biblica e as notas de rodapé (se a API as enviar no HTML).

## Leitura dos Termos de Uso da YouVersion Platform (revisão de 17/08/2026)
Licença gratuita, sem prazo, que qualquer parte pode encerrar com 30 dias de aviso. A YouVersion também pode parar ou mudar a oferta a qualquer momento, sem aviso (por isso o app cai no link se a API falhar). O acordo da Biblica termina junto com este.

Compatível com o nosso uso: sem cobrança pelo app, sem IA em conversa com pessoas, sem uso das marcas da YouVersion, chave em sigilo no servidor, nenhum dado pessoal de quem lê é enviado a eles (o servidor é quem chama a API).

Pontos de atenção (levar ao advogado):
1. **Foro e lei de Oklahoma (EUA)**; ações só no condado de Oklahoma; renúncia a ação coletiva.
2. **Indenização ampla** da igreja à YouVersion por qualquer ação de terceiros ligada ao app, ao uso pelos usuários ou ao uso das ferramentas. A responsabilidade da YouVersion é praticamente excluída ("como está").
3. **Dados de uso agregados** (sem identificar pessoas) pertencem à YouVersion, e a igreja não pode desligar o relatório de uso embutido na API.
4. **Dados do desenvolvedor** (quem registra o app) são repassados às editoras, como a Biblica, para conferir a licença.
5. Instalar correções de segurança indicadas por eles de imediato; a conta pode ser suspensa se não o fizer.
6. **Privacidade:** ao abrir o texto, o navegador carrega a folha de estilos da Bíblia de `cdn.youversion.com`, e a YouVersion passa a ver o IP de quem lê. Incluir uma linha sobre isso na próxima versão da política de privacidade (de preferência antes da produção, para evitar novo aceite geral).

## Leitura da Política de Privacidade da YouVersion (16/11/2025)
Vale para quem usa os aplicativos e sites deles. Para o nosso uso (API chamada pelo servidor, sem conta de usuário), o que importa:
- Quem abre `cdn.youversion.com` (a folha de estilos da Bíblia) entrega à YouVersion IP e dados do navegador. Eles guardam dados de cookies por cerca de 21 dias e a região aproximada pelo IP por cerca de 7 dias, e tratam os dados nos EUA.
- Não vendem dados, não fazem anúncios de terceiros e usam IA internamente para recomendar conteúdo e entender o uso.
- Textos **para baixar e ler offline** exigem repassar nome, e-mail ou telefone e país da pessoa à editora. **Nosso app não oferece download**, então isso não acontece. Manter assim.
- Dados da conta do desenvolvedor são repassados às editoras para conferir a licença.

Decisão pendente: incluir na política de privacidade do MER uma linha avisando que, ao abrir o texto da Bíblia no app, o navegador carrega a folha de estilos da YouVersion (nos EUA), que recebe o IP. Sugestão de texto: "Ao abrir o texto bíblico no app, seu navegador carrega a folha de estilos da YouVersion (EUA), que recebe seu endereço IP."
