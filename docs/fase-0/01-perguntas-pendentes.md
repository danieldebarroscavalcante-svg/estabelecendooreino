# Fase 0 · 1. Perguntas pendentes

São 30 perguntas em seis blocos. As do bloco A destravam o restante da Fase 0, e as outras podem vir aos poucos. Responda pelo número. Onde houver **Padrão proposto**, basta "ok" para aceitar.

Os itens 2 a 8 da Fase 0 (arquitetura, modelo de dados, permissões, telas, backlog, custo e análise do EVENTMER) começam depois das respostas do bloco A.

## A. Para destravar a Fase 0

1. **Acesso ao EVENTMER.** Não consegui abrir o repositório `cantemos` nesta sessão (acesso negado). Sem ele não dá para fazer a análise do item 8 nem o plano de migração. Você pode liberar o acesso ao `cantemos` nesta sessão ou colar aqui o `README.md` e o conteúdo de `docs/`.
   **Padrão proposto:** liberar o acesso.
2. **Cidade/UF e endereço completo do templo.** O endereço também é o centro do raio do check-in por localização.
3. **Domínio.** O domínio já está registrado? Onde fica o DNS (Registro.br, Hostinger, Cloudflare)? Já existe site ou e-mail nele que precisa continuar funcionando?
4. **Valor a partir do qual a despesa exige comprovante ([R$ X]).**
   **Padrão proposto:** R$ 100, ajustável pela tesouraria.
5. **Semanas sem presença para o alerta de membro afastado ([N]).** Este campo também está entre colchetes no prompt (seção 5, item 1), mas não constava na lista de pendências do documento.
   **Padrão proposto:** 3 semanas sem presença em culto e em célula, ajustável.

## B. Como a igreja funciona hoje

6. **Dados atuais dos membros.** Onde estão hoje os dados das cerca de 90 pessoas: planilha, outro sistema ou papel? Se for planilha, mande só os nomes das colunas (sem dados reais) para eu desenhar a importação.
7. **Situações de cadastro.** Quais a igreja usa? Por exemplo: visitante, congregado, novo convertido, membro, afastado, transferido, falecido. A membresia exige batismo?
8. **Cultos fixos.** Quais os dias e horários? Isso define as janelas de check-in e os modelos de escala.
9. **Células.** Quantas existem hoje, e já há rede ou supervisão acima delas?
   **Padrão proposto:** o modelo de dados já nasce com a hierarquia completa, e as telas mostram só os níveis em uso.
10. **Ministérios e departamentos.** Quais os nomes dos atuais? Viram o cadastro inicial e a primeira versão dos centros de custo.
11. **Kids.** Quantas crianças vêm por culto, quais as faixas etárias das salas e já existe impressora de etiquetas? O módulo é da Fase 2, mas isso afeta o modelo de dados.
12. **Jornada e consolidação.** A igreja já tem um caminho definido, como visitante, consolidação, batismo e membresia?
    **Padrão proposto:** primeiro contato com o visitante em até 48 h; sem contato, o caso sobe para o líder em 72 h e para o pastor em 5 dias.

## C. Financeiro

13. **Tesouraria hoje.** Como funciona: planilha, sistema ou contador externo? Se houver contador, qual formato de exportação ele aceita, e há um plano de contas a seguir?
14. **Conta de recebimento.** Em qual instituição está a chave Pix (CNPJ) onde cai o dízimo hoje? A conta do Itaú é a principal da igreja?
15. **Prestação de contas.** O exercício segue o ano civil? Com que frequência o estatuto exige prestação de contas em assembleia?
16. **Cartão nas contribuições.**
    **Padrão proposto:** só Pix na Fase 1, que tem taxa menor, e cartão na Fase 2.

## D. Infraestrutura e contas

17. **VPS.** A KVM 2 já está contratada? Roda algo hoje, ou posso usá-la só para este sistema?
18. **Homologação.** Uma segunda VPS dobraria o custo.
    **Padrão proposto:** homologação e produção na mesma VPS, com limites de memória para a homologação; o desenvolvimento roda local.
19. **E-mail transacional.** Qual serviço o EVENTMER usa hoje?
    **Padrão proposto:** manter o mesmo, se for SES ou Resend.
20. **Arquivos.**
    **Padrão proposto:** Cloudflare R2 em vez de MinIO. O plano gratuito tem 10 GB, os backups já precisam ir para fora da VPS e o MinIO ocuparia memória. Para isso, é preciso criar uma conta na Cloudflare.
21. **Teto de gasto mensal** com serviços, fora a VPS. Uso na estimativa de custo do item 7.
22. **WhatsApp oficial (Fase 2).** A igreja tem conta no Meta Business e um número que possa ficar dedicado à API? A Meta cobra as mensagens de marketing.
23. **YouTube.** Qual o link do canal, para o ao vivo?

## E. LGPD e identidade

24. **Encarregado (DPO) e textos legais.** Quem será o encarregado? Já existem termo de uso e política de privacidade?
    **Padrão proposto:** eu redijo um modelo e um advogado revisa antes da produção.
25. **Identidade visual.** Mande o logo em vetor (SVG ou PDF) e diga o nome do app que aparece na tela inicial do celular (por exemplo, "MER").

## F. Mudanças no prompt para você aprovar

Pela seção 6 do prompt, cada mudança vira um ADR depois do seu "ok".

26. **Next.js 14 → versão estável atual.** O prompt fixa a 14 para casar com o EVENTMER, mas ela é de 2023, e um projeto novo já nasceria defasado. As telas do EVENTMER serão refeitas no novo design system de qualquer forma, então a migração de versão entra nesse trabalho.
    **Padrão proposto:** usar a versão estável atual.
27. **Login com Apple só na Fase 2.** O login com Apple exige a conta de desenvolvedor da Apple (US$ 99/ano), que ainda não existe.
    **Padrão proposto:** na Fase 1, link mágico ou código por e-mail e login com Google; Apple entra junto com os apps nas lojas.
28. **Sem Coolify.**
    **Padrão proposto:** Docker Compose, Caddy e deploy pelo GitHub Actions. Isso cobre o necessário e poupa memória na VPS de 8 GB.
29. **Histórico do EVENTMER.**
    **Padrão proposto:** copiar o código para o módulo de Eventos, com referência ao repositório original; o histórico fica no `cantemos`, que é arquivado só para leitura depois da troca.
30. **Troca do EVENTMER.** Há eventos com inscrição aberta nos próximos meses? Os links públicos usam domínio próprio ou `*.vercel.app`? No segundo caso, mantemos um redirecionamento na Vercel depois da mudança.

## O que eu levanto sozinho na Fase 0

Estes pontos não precisam de resposta sua:

- Licenciamento da NAA (Sociedade Bíblica do Brasil) e da NVI (Biblica), e se há API autorizada.
- Taxas de Pix e cartão no Mercado Pago, no PagSeguro e no Itaú, e qual deles oferece Pix Automático por API.
- Limites do push web no iPhone: só funciona com o app instalado na tela inicial, a partir do iOS 16.4. Isso afeta o texto de onboarding do PWA.
