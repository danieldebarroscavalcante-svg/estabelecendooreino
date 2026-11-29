# Fase 0 · 4. Matriz de permissões

Cada papel vale dentro de um escopo (a pessoa, a célula, a rede, o ministério ou a igreja inteira), e quem tem vários papéis soma as permissões. Dado pastoral, aconselhamento e oração privada são exceção à soma: só papel pastoral os acessa, nem o administrador técnico.

## Legenda

| Código | Significado |
|---|---|
| **V** | ver |
| **E** | criar e editar |
| **A** | aprovar |
| **X** | excluir ou anonimizar |
| **⤓** | exportar |
| **—** | sem acesso |
| sem sufixo | igreja inteira |
| ·p | só o próprio (e a própria família) |
| ·c | células que lidera |
| ·r | células da sua rede ou supervisão |
| ·m | ministérios que lidera |
| ·t | turma ou evento a que está atribuído |

Colunas: **Vis** visitante · **Mem** membro · **Vol** voluntário · **LCé** líder de célula · **Sup** supervisor ou coordenador de rede · **LMi** líder de ministério · **Sec** secretaria · **Tes** tesouraria · **CF** conselho fiscal (opcional) · **Pas** pastor · **PP** pastor presidente · **AdT** administrador técnico.

## Matriz

| Módulo · ação | Vis | Mem | Vol | LCé | Sup | LMi | Sec | Tes | CF | Pas | PP | AdT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Perfil e família próprios | E·p X·p ⤓·p | E·p X·p ⤓·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p |
| Cadastro de pessoas | — | — | — | V·c | V·r | V·m | V E ⤓ | V¹ | — | V E | V E X ⤓ | — |
| Jornada e consolidação | — | — | — | V E·c | V·r | — | V | — | — | V E A | V E A | — |
| Cuidado pastoral (visitas, notas) | — | — | — | E·c² | V·r² | — | — | — | — | V E | V E | — |
| Alerta de membro afastado | — | — | — | V E·c | V·r | V·m | — | — | — | V E | V E | — |
| Aconselhamento | — | E·p | — | — | — | — | — | — | — | V E | V E | — |
| Oração: mural | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E A | V E A | — |
| Oração: só intercessores | — | E·p | — | — | — | V·m³ | — | — | — | V | V | — |
| Oração: só pastores | — | E·p | — | — | — | — | — | — | — | V | V | — |
| Células e participantes | V⁴ | V·p | — | V E·c | V E·r | — | V | — | — | V E | V E A | — |
| Relatório de célula | — | — | — | E·c | V·r | — | V | V⁵ | — | V | V | — |
| Ministérios e membros | — | V·p | V·p | — | — | V E·m | V E | — | — | V E | V E A | — |
| Escalas | — | — | V E·p⁶ | — | — | V E A·m | V | — | — | V | V | — |
| Presença e check-in | — | E·p | E⁷ | V E·c | V·r | V·m | V E | — | — | V E | V E ⤓ | — |
| Kids | — | E·p | E⁸ | — | — | V E A·m | V | — | — | V | V | — |
| Eventos: inscrição | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p | E·p |
| Eventos: gestão | — | — | E·t⁹ | — | — | V E·m | V E ⤓ | V⁵ | V⁵ | V E | V E A ⤓ | — |
| Contribuições próprias | — | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p | V E·p |
| Contribuições de todos | — | — | — | — | — | — | — | V E ⤓ | V¹⁰ | V¹⁰ | V ⤓ | — |
| Lançamentos, contas a pagar e receber | — | — | — | — | — | E·m¹¹ | — | V E | V | V¹⁰ | V A | — |
| Aprovação de despesas | — | — | — | — | — | — | — | — | — | — | A | — |
| Orçamento | — | — | — | — | — | V·m | — | V E | V | V | V E A | — |
| Relatórios financeiros e assembleia | — | V¹² | — | — | — | V·m | — | V ⤓ | V ⤓ | V | V ⤓ | — |
| Campanhas | V | V | V | V | V | V | V | V E | V | V E | V E A | — |
| Patrimônio | — | — | — | — | — | V·m | V E | V | V | V | V E X | — |
| Reservas de espaços | — | — | — | E·c | E·r | E·m | V E A | — | — | E | V E A | — |
| Secretaria, documentos e carteirinha | — | V E·p¹³ | V·p | V·p | V·p | V·p | V E | — | — | V | V E A | — |
| Comunicação segmentada | — | — | — | E·c | E·r | E·m | E | — | — | E | E A | — |
| Conteúdo e site | V | V | V | V | V | V | V E | — | — | V E | V E A | — |
| Cursos e EBD | — | E·p | E·t¹⁴ | — | — | V E·m | V E | — | — | V E | V E | — |
| Painel de saúde | — | — | — | V·c | V·r | V·m | V | V⁵ | V⁵ | V | V | — |
| Papéis, usuários e configurações | — | — | — | — | — | — | — | — | — | — | V E A | V E |
| Auditoria | — | — | — | — | — | — | — | — | V¹⁵ | — | V | V¹⁶ |
| Pedidos LGPD do titular | E·p | E·p | E·p | E·p | E·p | E·p | V E | — | — | — | V A | — |

## Notas

1. Tesouraria vê nome e CPF, só para emitir recibos e conciliar contribuições. Não vê situação, jornada nem dados de família.
2. O líder de célula registra que fez contato e recebe o alerta, mas não lê notas pastorais. O supervisor vê só que houve contato, sem conteúdo.
3. Intercessor é quem participa do ministério de intercessão, sem papel separado. Quem lidera esse ministério também modera os pedidos.
4. Visitante vê o mapa das células com ponto aproximado e horário. O endereço exato só aparece depois que o líder aceita o pedido.
5. Só valores agregados (total de ofertas da célula, arrecadação do evento), sem nomes.
6. O voluntário confirma, recusa, pede troca e informa indisponibilidade nas próprias escalas.
7. O voluntário da recepção lê QR de presença e de eventos. Quem entra pelo código da recepção do EVENTMER, sem conta, só faz check-in do evento daquele código.
8. O voluntário do Kids faz check-in e check-out e chama o responsável. Ele vê só o ícone de alerta de saúde; o texto da restrição aparece para o líder do ministério infantil.
9. Voluntário atribuído a um evento (produção ou recepção, como no EVENTMER).
10. Valores agregados por fundo, mês e centro de custo. O valor individual de cada membro fica restrito à tesouraria e ao pastor presidente.
11. O líder de ministério lança pedidos de despesa do próprio centro de custo; quem efetiva é a tesouraria.
12. O membro vê o relatório publicado para a assembleia, nunca os lançamentos.
13. O membro pede declaração ou carta e vê a própria carteirinha.
14. O professor vê e edita a própria turma: aulas, presença e notas.
15. O conselho fiscal vê só a trilha de auditoria do financeiro.
16. O administrador técnico vê a trilha de auditoria sem o conteúdo dos registros. Ela nunca guarda texto pastoral, só "quem abriu qual registro e quando".

## Regras que a matriz não mostra

- **Soma de papéis, com uma exceção.** Uma pessoa com vários papéis tem a união das permissões. A exceção são os dados pastorais: eles exigem o papel de pastor ou pastor presidente, e nenhum outro papel os libera.
- **Escopo na consulta.** O escopo é aplicado na camada de dados em toda consulta, não só na tela ([ADR 0009](../adr/0009-dados-sensiveis.md)). Um líder de célula que chama a API de outra célula recebe 404.
- **2FA.** Todo papel a partir de líder de célula exige 2FA ([ADR 0004](../adr/0004-autenticacao.md)).
- **Validade.** Papéis podem ter data de fim, para cargos com mandato ou substituições temporárias.
- **Delegação de aprovação.** Hoje só o pastor presidente aprova despesas. A regra de alçada (`approval_rule`) permite delegar faixas de valor a outro papel no futuro, sem mudar código.
- **Direitos do titular valem para todos.** Visitantes com conta também exportam os próprios dados e pedem correção ou exclusão (LGPD, art. 18). A exclusão é sempre um pedido, resolvido pela secretaria e aprovado pelo pastor presidente.
- **Encarregado (DPO).** É uma pessoa indicada nas configurações da igreja, não um papel. Ela recebe os pedidos LGPD junto com a secretaria.
- **Sem acesso implícito.** O administrador técnico configura o sistema e os papéis, mas não tem acesso a dados de pessoas, financeiro ou pastoral. Se precisar investigar um problema, usa dados de homologação.
- **Papéis sensíveis exigem o pastor presidente.** Atribuir os papéis de pastor, pastor presidente, tesouraria ou conselho fiscal fica pendente até o pastor presidente aprovar. Ninguém aprova a atribuição de um papel a si mesmo. Sem essa regra, o administrador técnico poderia se dar o papel de pastor e abrir os dados pastorais.
