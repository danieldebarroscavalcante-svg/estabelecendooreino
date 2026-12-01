# Redirecionamentos do EVENTMER

Projeto mínimo para a Vercel. Ele substitui o site `cantemos-frontend.vercel.app` no dia da troca: os links já divulgados passam a abrir o sistema novo ([análise, seção 6](../../docs/fase-0/08-analise-eventmer.md#6-troca-de-hospedagem-e-links-públicos)).

| Endereço antigo | Vai para |
|---|---|
| `/e/:slug` | `estabelecendooreino.com/e/:slug` |
| `/ingresso/:token` | `estabelecendooreino.com/ingresso/:token` |
| `/checkin/:slug` | `estabelecendooreino.com/recepcao/evento/:slug` |
| `/painel/*` | `estabelecendooreino.com/painel/eventos` |
| qualquer outro | `estabelecendooreino.com/` |

O passo a passo do dia está em [`docs/operacao/migracao-eventmer.md`](../../docs/operacao/migracao-eventmer.md). Não publique este projeto antes da migração: enquanto o EVENTMER estiver no ar, ele continua servindo o site antigo.
