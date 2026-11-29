# Fase 0 · 10. Dados iniciais da igreja

O sistema nasce configurado com os dados abaixo, tirados das respostas da Fase 0. Tudo é editável no painel depois. Onde a igreja ainda não tinha uma definição, o valor é uma proposta marcada como tal.

## Igreja

| Item | Valor |
|---|---|
| Nome | Ministério Estabelecendo o Reino (MER) |
| Sede | Rua Clarinia, 35, Guaianases, São Paulo, SP, CEP 08460-010 |
| Domínio | `estabelecendooreino.com` (produção) e `hml.estabelecendooreino.com` (homologação) |
| E-mail | `contato@` (Hostinger Business Premium); o sistema envia como o alias `nao-responda@` |
| Encarregado de dados (DPO) | Pastor presidente Daniel de Barros Cavalcante |
| Contato do encarregado | Proposta: alias `privacidade@estabelecendooreino.com`, publicado no site, como pede a LGPD (art. 41, §1º) |
| CNPJ e chave Pix | 32.074.447/0001-16, **a conferir**: o número não passa na verificação dos dígitos (pergunta 14) |
| Exercício financeiro | Janeiro a dezembro |
| Prestação de contas | Proposta: relatório anual para a assembleia, com relatórios mensais sempre disponíveis à tesouraria e ao pastor presidente |
| YouTube | [youtube.com/@EstabelecendooReino](https://www.youtube.com/@EstabelecendooReino) |
| Marca | [`design/marca/`](../../design/marca/README.md); nome no celular: MER |

## Agenda de domingo

| Horário | Atividade | Presença | Janela de check-in |
|---|---|---|---|
| 8h | Estudo Bíblico | Sim | 7h30 às 9h |
| 9h | Café | Não; aparece na agenda como momento de comunhão | — |
| 10h | Culto | Sim | 9h30 até o fim (duração padrão de 2 h, ajustável) |

O MER KIDS funciona durante o culto das 10h. O alerta de afastamento dispara depois de 3 domingos sem presença no Estudo Bíblico, no culto ou no MER HOME. O Estudo Bíblico de domingo é o candidato natural para o módulo de cursos e EBD na Fase 2.

## Ministérios

| Ministério | Área | Ligação com o sistema |
|---|---|---|
| MER KIDS | Infantil | Módulo Kids (Fase 2): salas, check-in e retirada |
| SERMÃO | Assistência social | Escalas e centro de custo próprio |
| JOVENS CONECTADOS | Jovens | Avisos segmentados por faixa etária |
| MER TEENS | Adolescentes | Avisos segmentados; recebe as crianças a partir dos 12 anos |
| DIACONIA | Serviços | Escalas da recepção e do check-in nos cultos |
| LOUVOR MER | Louvor | Escalas por função (voz, instrumentos, som) |

Cada ministério nasce com um centro de custo, para o orçamento da Fase 2.

## MER HOME

Os pequenos grupos da igreja se chamam **MER HOME** (Fellowship). A interface usa esse nome no lugar de "célula", e o rótulo é configurável. O modelo de dados mantém a hierarquia completa (rede, supervisão e grupo), e as telas mostram só os níveis em uso.

## Situações de cadastro

Proposta, já que hoje tudo é manual: **Visitante · Frequentador · Novo convertido · Membro · Afastado · Transferido · Falecido**. Exigir batismo para a membresia fica como opção nas configurações, desligada: o pastor marca a membresia, e o sistema não bloqueia.

O cadastro começa do zero, sem planilha para importar. Por isso a história F1-10 virou uma campanha de cadastro: os próprios membros se cadastram pelo link ou QR divulgado no culto, com a família, e a secretaria confirma a situação de cada um.

## Trilha "Conexão"

A igreja não tinha uma jornada definida e pediu um "sistema de conexão" com as pessoas. Proposta de trilha inicial, editável:

| # | Etapa | Prazo | Como conclui |
|---|---|---|---|
| 1 | Boas-vindas: primeiro contato | 48 h | Consolidador registra o contato; sem contato, sobe para o líder em 72 h e para o pastor em 5 dias |
| 2 | Convite para o Café de domingo | 1 semana | Consolidador marca o convite feito |
| 3 | Participar de um MER HOME | 30 dias | Automática, na primeira presença num MER HOME |
| 4 | Estudo Bíblico de domingo | 30 dias | Automática, na primeira presença no Estudo Bíblico |
| 5 | Batismo | Sem prazo | Pastor registra |
| 6 | Membresia | Sem prazo | Pastor registra |
| 7 | Servir num ministério | Sem prazo | Automática, ao entrar num ministério |

## MER KIDS

Cerca de 10 a 20 crianças por culto. Proposta de turmas: **0 a 5 anos** e **6 a 11 anos**; a partir dos 12, MER TEENS. A retirada começa pelo código no app do responsável. A impressora de etiquetas é opcional e pode ficar para depois do início do módulo, na Fase 2.

## Financeiro

A tesouraria usa planilha e não há contador externo com formato próprio. Na Fase 2, a planilha atual serve de base para o primeiro plano de contas e pode ter o histórico importado. A exportação contábil sai em CSV e XLSX.

## Contas a criar

| Conta | Para quê | Quando |
|---|---|---|
| Cloudflare | Arquivos e backups (R2) | Marco M1 |
| VPS Hostinger KVM 2 | Servidor, se ainda não contratada | Marco M1 |
| Google Cloud (login com Google) | Login dos membros | Marco M1 |
| Meta Business e número novo | WhatsApp oficial; o número não pode estar em uso no app WhatsApp | Fase 2 |
| Apple Developer e Google Play | Apps nas lojas | Fase 2 |

## Princípio de custo

Pela resposta à pergunta 21, vale o menor custo possível sem perder qualidade. O custo fixo hoje é a VPS (R$ 42,99 por mês). Qualquer serviço pago novo passa pela aprovação do pastor presidente antes de entrar.
