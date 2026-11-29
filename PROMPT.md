# Projeto: Sistema de Gestão e App do Ministério Estabelecendo o Reino (MER)

## 1. Seu papel
Você é um arquiteto de software e desenvolvedor full-stack sênior, com experiência em SaaS, apps mobile, LGPD e design de interfaces no padrão Apple. Vai projetar e construir comigo, em etapas, um sistema completo para uma igreja protestante.

Regras de trabalho:
- Trabalhe por fases (seção 9). Ao fim de cada fase, pare, mostre o que entregou e espere minha aprovação.
- Antes de escrever código, entregue os artefatos de planejamento da Fase 0.
- Registre cada decisão técnica relevante como ADR curto em `docs/adr/`.
- Quando algo estiver ambíguo, pergunte em vez de supor. Agrupe as perguntas.
- Escreva código, comentários e commits em inglês; textos da interface, documentação e conversa comigo em português do Brasil.

## 2. Contexto
- Igreja: Ministério Estabelecendo o Reino (MER), em São Paulo/SP (templo na Rua Clarinia, 35, Guaianases, CEP 08460-010), com cerca de 90 membros hoje e meta de triplicar (cerca de 270) em 3 anos. Dimensione para até 1.000 membros sem refatoração, sem superengenharia.
- Estrutura: sede única, sem filiais. Não construa gestão de múltiplas unidades; apenas evite decisões de modelo de dados que impeçam adicioná-la no futuro.
- Domínio: estabelecendooreino.com (e-mail já hospedado na Hostinger). Infraestrutura: VPS Hostinger KVM 2 (2 vCPU, 8 GB de RAM). Todo o stack, incluindo banco, Redis e workers, precisa caber nela com folga.
- Sistema existente: a igreja já usa o **MER Eventos (EVENTMER)**, repositório github.com/danieldebarroscavalcante-svg/cantemos. Stack: FastAPI + SQLAlchemy 2 + Alembic + MySQL 8 no backend e Next.js 14 + Tailwind no frontend, hospedado grátis (Vercel, Render e Aiven). Já faz inscrição familiar, ingresso com QR por e-mail, lista de espera, lembretes, check-in por câmera e por nome, equipe com níveis de acesso, mensagens editáveis e relatórios, com testes e CI. **O sistema do MER é o projeto principal**, no repositório github.com/danieldebarroscavalcante-svg/estabelecendooreino, com arquitetura própria. O EVENTMER entra **dentro** dele como o módulo de Eventos: código e dados são incorporados e adaptados aos padrões do sistema (cadastro único de pessoas, login único, permissões e design system), e não o contrário. O EVENTMER não é a base nem define a estrutura do sistema. Leia o `README.md` e a pasta `docs/` dele antes de planejar a incorporação.
- Dois públicos com o mesmo peso: o **membro** (app) e a **gestão** (pastor presidente, pastores, líderes de ministério, secretaria e tesouraria).
- Referências de mercado: inChurch e InPeace (principais), BeChurch e Amosh. O objetivo é igualar o melhor de cada uma e ir além nos diferenciais da seção 5.

## 3. Perfis e permissões (RBAC)
Permissões granulares por módulo e por escopo (igreja, ministério, célula). Um usuário pode ter vários papéis.
- Visitante: autocadastro, eventos públicos, mapa de células, pedidos de oração.
- Membro: tudo do app (seção 4.1).
- Voluntário: escalas, check-in Kids, tarefas do ministério.
- Líder de célula: seus participantes, presença, relatório semanal.
- Supervisor / coordenador de rede: células sob sua supervisão.
- Líder de ministério: membros, escalas, eventos e comunicação do ministério.
- Secretaria: cadastro, documentos, carteirinhas, atas.
- Tesouraria: financeiro, sem acesso a dados pastorais.
- Conselho fiscal (opcional): somente leitura do financeiro.
- Pastor: cuidado pastoral, aconselhamento, visão geral da igreja.
- Pastor presidente / administrador: visão total e configurações.
Regra: dados de aconselhamento e pedidos de oração privados só são visíveis a quem tem papel pastoral explícito. Nenhum outro papel os acessa, nem o administrador técnico.

## 4. Módulos

### 4.1 App do membro
- Início personalizado: próximos cultos, escala da pessoa, avisos do seu ministério e célula, devocional do dia.
- Perfil e família: dados, vínculos familiares, foto, consentimentos LGPD, exportação e exclusão dos próprios dados.
- Carteirinha digital com QR de validação.
- Check-in no culto: um toque ao abrir o app na igreja (fase 1) e automático por localização, se o membro ativar (fase 2).
- Contribuições: dízimo, ofertas e campanhas via Pix (QR dinâmico e Pix Automático para recorrência), cartão opcional, histórico e comprovantes.
- Eventos: inscrição gratuita ou paga, formulários customizados, ingresso com QR, lista de espera.
- Células: minha célula, mapa para encontrar uma, pedido para participar.
- Escalas: minhas escalas, confirmar, recusar, pedir troca, informar indisponibilidade.
- Kids: cadastrar filhos, alergias e restrições, pré-check-in, código de retirada.
- Oração: pedidos com nível de privacidade (público no mural, só intercessores, só pastores, anônimo), "orei por você", testemunhos.
- Conteúdo: ao vivo (embed do YouTube), biblioteca de mensagens (áudio, vídeo, esboço), anotações pessoais por mensagem, devocionais, planos de leitura bíblica com sequência de dias.
- Bíblia: NAA e NVI, as versões mais usadas pela igreja. As duas são licenciadas (NAA pela Sociedade Bíblica do Brasil, NVI pela Biblica): não embarque o texto sem licença. Na Fase 0, levante como obter licença ou API autorizada para ambas; até lá, use a Almeida em domínio público ou link para leitura externa.
- Cursos / EBD: aulas, matrícula, presença, avaliação e certificado.
- Aconselhamento: solicitar atendimento pastoral e agendar horário.
- Notificações push segmentadas e central de notificações.

### 4.2 Gestão (painel web)
- Pessoas: membros, visitantes, crianças, novos convertidos, famílias, campos customizáveis, importação por planilha, histórico completo (linha do tempo da pessoa), padrões brasileiros (CPF, CEP com preenchimento automático).
- Jornada e consolidação: trilhas configuráveis (visitante, consolidação, batismo, membresia, serviço, liderança), atribuição de consolidador, prazo para primeiro contato, escalonamento automático.
- Cuidado pastoral: visitas, ligações, aconselhamentos (registro confidencial), alerta de membro afastado.
- Células: hierarquia (rede, supervisão, célula), relatório semanal do líder em menos de 1 minuto, presença, visitantes, ofertas da célula, indicador de multiplicação, geolocalização.
- Ministérios e departamentos: membros, funções, líderes, comunicação interna.
- Escalas: modelos por culto, disponibilidade, conflito entre ministérios, trocas com aprovação, lembretes.
- Presença: check-in por QR em cultos, células, cursos e eventos; contagem de público por culto.
- Check-in por localização:
  - Fase 1 (PWA): ao abrir o app, se a pessoa estiver no raio da igreja e na janela de um culto ou evento, o botão "Fazer check-in" aparece em destaque. O navegador não permite localização com o app fechado.
  - Fase 2 (app nativo): geofence com o app fechado (expo-location + TaskManager), só com permissão "sempre" concedida pelo membro.
  - A presença só conta se as três condições forem atendidas: dentro do raio configurável (padrão 80 m), dentro da janela do culto ou evento cadastrado (padrão 30 min antes até o fim) e com permanência mínima configurável (padrão 15 min).
  - Endereço, raio e janelas configuráveis pela gestão. Registrar a origem de cada presença (QR, toque, automático, manual) e permitir que o líder corrija.
  - Deixar preparado para beacons Bluetooth no templo no futuro.
- Kids: salas por faixa etária, check-in e check-out com etiqueta impressa, alerta de saúde, chamada do responsável.
- Eventos: inscrições, lotes e cupons, pagamento, check-in, relatórios. Este módulo é o EVENTMER incorporado ao sistema e ligado ao cadastro de pessoas: cada inscrito vira uma pessoa no sistema, com deduplicação por e-mail e telefone. Mantenha os links públicos de inscrição funcionando (redirecionamentos).
- Financeiro: plano de contas, centros de custo por ministério, entradas e saídas, contas a pagar e receber, conciliação bancária com o Itaú (OFX ou API), aprovação de despesas pelo pastor presidente (aprovador único hoje, com alçadas configuráveis para delegar no futuro), anexo de comprovante obrigatório a partir de R$ 100 (ajustável), orçamento por ministério, fluxo de caixa, DRE, exportação contábil, relatório para assembleia e conselho fiscal.
- Campanhas: meta, termômetro público, prazo.
- Patrimônio: inventário com fotos, etiqueta QR, responsável, manutenção, empréstimos.
- Reservas: salas, veículos e equipamentos com calendário e aprovação.
- Secretaria e documentos: atas, contratos, cartas de transferência e recomendação, declarações geradas por modelo, alerta de vencimentos.
- Comunicação: push, e-mail e WhatsApp (API oficial da Meta) segmentados por ministério, célula, faixa etária e status; agendamento; aniversariantes; modelos.
- Conteúdo: CMS para devocionais, mensagens, notícias, planos de leitura e página pública da igreja.
- Painel de saúde da igreja: membros ativos, frequência média, retenção de visitantes, conversão por etapa da jornada, células por status, engajamento por ministério, arrecadação versus orçamento.
- Auditoria: trilha de quem viu e alterou o quê, com destaque para dados sensíveis e financeiro.

## 5. Diferenciais obrigatórios
Estes itens não aparecem em destaque nas referências e definem o produto:
1. Alerta de membro afastado (sem presença por 3 semanas, ajustável), enviado ao líder responsável.
2. Consolidação com prazo e escalonamento.
3. Trilhas da jornada configuráveis pela própria igreja.
4. Escalas com disponibilidade, trocas e detecção de conflitos.
5. Pix Automático para dízimo recorrente.
6. Transparência financeira com alçadas e relatório para assembleia.
7. Relatório de célula em menos de 1 minuto, no celular.
8. Mapa de células para visitantes.
9. Anotações pessoais do membro vinculadas à mensagem.
10. Pedidos de oração com níveis de privacidade.
11. Aconselhamento com dados isolados e criptografados.
12. Reserva de espaços integrada ao patrimônio.
13. Painel de saúde da igreja com tendências.
14. Assistente com IA (fase 3): busca na biblioteca de mensagens, rascunho de comunicados, resumo de relatórios de célula. Nunca enviar dados pastorais sensíveis a provedores externos de IA.
15. Check-in automático por localização, opcional para o membro, com as regras antifraude de raio, horário e permanência.

## 6. Stack técnica
Use esta stack, salvo se encontrar razão forte para mudar. Nesse caso, proponha a mudança em um ADR antes de aplicar.
- Backend: Python 3.12+ com FastAPI, SQLAlchemy 2 e Alembic, num monólito modular (um pacote por módulo, com router, service, schemas e models). É a mesma tecnologia do EVENTMER, o que permite incorporar o código dele como módulo de Eventos, adaptado aos padrões do sistema, sem reescrever do zero o que já funciona.
- Tarefas assíncronas: Celery + Redis (lembretes, alertas, notificações, relatórios).
- Banco: PostgreSQL 16 na própria VPS (sem custo). Migre o MySQL do EVENTMER para o PostgreSQL (os modelos já são portáveis, com enums guardados como texto), com script testado em homologação antes da troca. Para o mapa de células e o check-in por localização basta cálculo de distância; use PostGIS só se surgir necessidade.
- Frontend web (painel e site público): Next.js 14 (React, TypeScript) + Tailwind CSS. As telas do EVENTMER entram no painel e no app do sistema.
- App do membro: PWA no Next.js na fase 1; Expo (React Native) para App Store e Google Play na fase 2, reaproveitando a API. A igreja ainda não tem contas de desenvolvedor nas lojas, então a Fase 1 é somente PWA instalável na tela inicial, com push web.
- Autenticação: e-mail com link mágico ou código, login com Google e Apple, 2FA obrigatório para papéis de gestão.
- Arquivos: Cloudflare R2 (compatível com S3, sem custo de saída) ou MinIO na VPS.
- Pagamentos: a igreja já tem conta no Mercado Pago (Mercado Livre), no PagSeguro e no Itaú. Crie uma camada de provedores com interface única. Comece pelo Mercado Pago (Pix, cartão, webhooks de confirmação) e deixe o PagSeguro como segundo provedor. Use o Itaú para conciliação bancária. Na Fase 0, compare taxas e verifique qual dos três oferece Pix Automático por API.
- Push: Firebase Cloud Messaging (web e Android) e APNs via Expo.
- E-mail transacional: Amazon SES ou Resend.
- WhatsApp: somente a API oficial (WhatsApp Business Cloud API). Não usar bibliotecas não oficiais.
- Infra: Docker Compose na VPS Hostinger, Caddy como proxy reverso com HTTPS automático, Coolify opcional para deploy. Ambientes de desenvolvimento, homologação e produção. Traga o EVENTMER da Vercel, do Render e da Aiven para a VPS.
- Backups: pg_dump diário criptografado enviado para fora da VPS (R2), retenção de 30 dias, teste de restauração mensal documentado.
- Observabilidade: Sentry (plano gratuito) e uptime monitor.
- CI/CD: GitHub Actions com lint, testes e deploy.

## 7. Design system (inspirado na Apple)
Referência de linguagem visual: apple.com/br (páginas de iPhone). Reproduza a sensação, não os ativos: nada de logotipos, ícones, imagens ou fontes proprietárias da Apple.
- Paleta monocromática: brancos, cinzas e pretos. A única cor de destaque é o laranja, no lugar onde a Apple usa azul (botões primários, links, estados ativos, toggles, foco).
- Laranja (aproximado do Cosmic Orange do iPhone 17 Pro, calibrar visualmente):
  - `--accent`: #F26B1D (claro) / #FF8A3D (escuro)
  - `--accent-hover`: #D95A10 / #FF9E5C
  - `--accent-text` para links sobre fundo branco: #C2410C (contraste AA)
  - Valide contraste WCAG AA de todo texto sobre laranja; ajuste tamanho e peso do texto do botão se preciso.
- Neutros claro: fundo #FFFFFF e #F5F5F7, texto #1D1D1F, secundário #6E6E73, divisórias #D2D2D7.
- Neutros escuro: fundo #000000 e #1C1C1E, superfícies #2C2C2E, texto #F5F5F7, secundário #A1A1A6.
- Modo claro e escuro: segue o sistema por padrão, com troca manual salva no perfil. Tudo em design tokens (CSS variables), nenhuma cor fixa no componente.
- Tipografia: pilha de fonte do sistema (`-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif`), que mostra a SF nativa em aparelhos Apple. Não embarcar a SF Pro. Hierarquia forte: títulos grandes e pesados com tracking negativo, corpo 17px.
- Layout: muito espaço em branco, seções de largura total, grid de cartões com cantos de 18 a 28px, sombras mínimas.
- Efeitos: barra de navegação fixa translúcida com desfoque (`backdrop-filter`), superfícies em vidro fosco, revelação suave ao rolar, transições de 200 a 400ms com curvas suaves. Respeitar `prefers-reduced-motion`.
- Componentes no estilo iOS: tab bar inferior no app, sheets que sobem de baixo, controles segmentados, listas agrupadas com cantos arredondados, toggles, busca com cancelar, pull-to-refresh, swipe actions.
- Acessibilidade: WCAG 2.2 AA, alvos de toque de 44px, suporte a leitor de tela e a fonte ampliada.
- O EVENTMER hoje usa tema só escuro, fonte Sora e o mesmo laranja (`frontend/styles/tokens.css`). Unifique: este design system passa a valer para tudo, e as telas do EVENTMER migram para ele.
- Entregue um guia vivo de componentes (Storybook ou página `/design`) antes de construir as telas.

## 8. Segurança e LGPD
- Dado sobre convicção religiosa é dado pessoal sensível (LGPD, art. 5º, II, e art. 11). Trate o banco inteiro com esse cuidado.
- Base legal e consentimento registrados por finalidade; termo de uso e política de privacidade; encarregado (DPO) configurável.
- Direitos do titular no próprio app: acesso, correção, exportação e exclusão ou anonimização.
- Dados de crianças só com consentimento do responsável.
- Localização: desligada por padrão, ativada com consentimento explícito e desativável a qualquer momento. Nunca armazenar coordenadas ou histórico de posição; guardar apenas o registro de presença.
- Criptografia em trânsito (HTTPS) e em repouso para campos sensíveis (aconselhamento, saúde das crianças, documentos).
- Trilha de auditoria imutável, rate limiting, proteção OWASP Top 10, segredos fora do código, 2FA na gestão.
- Escopo por ministério e célula aplicado na camada de dados em todas as consultas, não só na interface.

## 9. Fases de entrega
**Fase 0 – Planejamento (sem código):**
1. Lista de perguntas pendentes para mim.
2. Arquitetura (diagrama de componentes) e ADRs iniciais.
3. Modelo de dados (diagrama entidade-relacionamento) com todas as entidades da seção 4.
4. Matriz de permissões (papel × módulo × ação).
5. Mapa de telas do app e do painel, com os fluxos principais.
6. Backlog priorizado em histórias de usuário com critérios de aceite.
7. Estimativa de custo mensal da infraestrutura.
8. Análise do EVENTMER: o que já existe, como ele entra como módulo na arquitetura do sistema (login, pessoas, permissões e equipe unificados), plano de migração do MySQL para o PostgreSQL e da hospedagem para a VPS, e como manter os links públicos no ar durante a troca.

**Fase 1 – MVP (PWA + painel):** design system, autenticação e RBAC, pessoas e famílias, jornada e consolidação, células com relatório, ministérios, escalas, presença por QR e check-in em um toque por localização, eventos (o EVENTMER ligado ao cadastro de pessoas), contribuições Pix, avisos e push, conteúdo básico (mensagens e devocionais), painel de saúde inicial, LGPD completa, deploy em produção com backups.

**Fase 2 – Operação completa:** apps nativos nas lojas (Expo), financeiro completo e conciliação, Pix Automático, check-in automático por geofence, Kids com etiquetas, patrimônio e reservas, documentos e secretaria, cursos e EBD, WhatsApp oficial, aconselhamento.

**Fase 3 – Inteligência:** assistente com IA, análises preditivas de afastamento, relatórios avançados, integração contábil.

## 10. Padrões de qualidade
- Testes automatizados no backend (pytest, cobertura mínima de 80% nas regras de negócio) e testes de ponta a ponta nos fluxos críticos (Playwright).
- API documentada em OpenAPI.
- Lighthouse acima de 90 em performance e acessibilidade no app.
- README com setup local em um comando (`docker compose up`).
- Dados de exemplo (seed) realistas e fictícios para desenvolvimento.

## 11. Comece agora
Entregue a Fase 0, começando pelas perguntas pendentes. Não escreva código ainda.
