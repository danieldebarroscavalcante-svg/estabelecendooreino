# Fase 0 · 7. Custo mensal da infraestrutura

Na Fase 1, o sistema custa cerca de **R$ 43 por mês**, que é a VPS. Quando o plano da VPS renovar, sobe para cerca de **R$ 78 por mês**. O domínio e o e-mail a igreja já tem. Além disso há as taxas de Pix, que são proporcionais ao que entra (0,49% a 0,99% por transação, a confirmar). Na Fase 2 entram a conta da Apple (R$ 45 por mês, rateado) e o WhatsApp por mensagem.

Câmbio usado: US$ 1 = R$ 5,50; ajuste pela cotação do dia. Preços consultados em 28/11/2026, com fontes em [`09-pesquisas.md`](09-pesquisas.md).

## Fase 1

| Item | Custo mensal | Base do cálculo |
|---|---|---|
| VPS Hostinger KVM 2 | R$ 42,99 | Plano de 24 meses (R$ 1.031,76 à vista); renova a R$ 77,99 |
| Domínio `estabelecendooreino.com` | R$ 0 | Já registrado; a renovação é um custo que a igreja já tem |
| E-mail | R$ 0 | Hostinger Business Premium que a igreja já tem, com o alias `nao-responda@` |
| Cloudflare R2 | R$ 0 | Até 10 GB no plano gratuito; o primeiro ano deve usar 3 a 4 GB (backups de 30 dias, áudios e esboços das mensagens, fotos) |
| Push (FCM e Web Push) | R$ 0 | Gratuitos |
| Login com Google | R$ 0 | Gratuito |
| Sentry e monitor de disponibilidade | R$ 0 | Planos gratuitos; o EVENTMER já usa o UptimeRobot |
| GitHub Actions e Container Registry | R$ 0 | Dentro da cota gratuita, com limpeza de imagens antigas |
| Mapas (OpenStreetMap) e CEP (ViaCEP) | R$ 0 | Volume baixo, dentro das regras de uso gratuito |
| **Total fixo** | **R$ 42,99** | **R$ 77,99 depois da renovação da VPS** |

## Custos proporcionais ao uso

| Item | Custo | Exemplo |
|---|---|---|
| Pix pelo Mercado Pago (só ingresso de evento pago) | 0,49% a 0,99% por transação, a confirmar no painel | R$ 49 a R$ 99 a cada R$ 10.000 recebidos |
| Pix na chave CNPJ, QR gerado pelo app | Sem taxa de intermediador; o banco pode cobrar tarifa de recebimento PJ, conforme o pacote | Decidido na pergunta 35 ([ADR 0011](../adr/0011-pix-na-chave-cnpj.md)) |
| Pix pela API do Itaú | Tarifa por pacote ou por transação, a negociar | Pergunta 32 |
| R2 acima de 10 GB | Cerca de US$ 0,015 por GB por mês | 20 GB a mais custam cerca de R$ 1,65 por mês |

As taxas de Pix tendem a ser o maior custo do sistema: a cada R$ 10.000, o Mercado Pago pode levar até R$ 99, mais que o dobro da VPS. Por isso as contribuições usam o QR na própria chave CNPJ.

## Fase 2

| Item | Custo | Observação |
|---|---|---|
| Apple Developer Program | US$ 99 por ano (cerca de R$ 45 por mês) | Necessário para a App Store e para o login com Apple |
| Google Play | US$ 25 uma vez (cerca de R$ 138) | Pagamento único |
| WhatsApp Cloud API | Por mensagem, pela tabela da Meta | Mensagens de utilidade custam menos que as de marketing; estimativa na Fase 2, com o volume real |
| Cartão pelo Mercado Pago | A partir de 3,99% por transação, a confirmar | Só para quem escolher cartão |
| Impressora de etiquetas do Kids | Compra única, a cotar | Pergunta 11 |

## Quando o custo sobe

- **Memória da VPS:** se a folga cair abaixo de 1 GB, a primeira medida é desligar a homologação fora de uso; a segunda é passar para a KVM 4 ([ADR 0005](../adr/0005-implantacao-na-vps.md)).
- **R2:** passa de 10 GB quando a biblioteca de mensagens crescer. Um ano de áudios semanais ocupa cerca de 1,6 GB (52 mensagens de 30 MB).
- **E-mail:** se o sistema passar do teto de 1.500 envios por dia, passa para o SES, que custa menos de R$ 10 por mês nesse volume.

Para comparação, entre as referências de mercado só o Amosh publica preço: de R$ 29,90 a R$ 329,90 por mês.
