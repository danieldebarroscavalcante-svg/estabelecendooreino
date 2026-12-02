# Plano de resposta a incidentes de segurança

LGPD, art. 48, e Resolução CD/ANPD nº 15/2024. Incidente = acesso não autorizado, perda, vazamento ou alteração indevida de dados pessoais (exemplos: conta de líder invadida, e-mail enviado à pessoa errada, celular com acesso perdido, falha no servidor).

## Quem faz o quê
- **Quem percebeu** (qualquer pessoa): avisa o encarregado na hora, por privacidade@estabelecendooreino.com ou pelo telefone dele. Não apaga nada e não tenta "consertar sozinho".
- **Encarregado (Daniel de Barros Cavalcante):** conduz tudo. Impedido: a suplente (Carla Larentes Cavalcante).
- **Responsável técnico:** contém o problema (troca de chaves, bloqueio de contas, restauração).
- **Pastor presidente:** decide sobre comunicação pública.

## Prazos
| Quando | O que |
|---|---|
| Na hora | Avisar o encarregado; anotar data e hora em que a igreja ficou sabendo |
| Até 24 horas | Conter o problema (bloquear contas, trocar senhas e chaves, desligar o que vazou) e preservar as provas (não apagar registros) |
| Até 48 horas | Avaliar o risco (tabela abaixo) |
| **Até 3 dias úteis** do conhecimento | Se houver risco relevante: comunicar a **ANPD** e as **pessoas afetadas** |
| Depois | Relatório final e correção da causa |

Os operadores (Hostinger, Cloudflare) avisam "sem demora", sem prazo em horas. O prazo da igreja conta a partir do **momento em que ela soube**, então quem recebe esse aviso o encaminha ao encarregado no mesmo dia.

## Avaliar o risco
Há risco relevante se envolver **dados sensíveis** (participação na igreja, aconselhamento, saúde), **crianças**, **CPF ou dados financeiros**, **muitas pessoas** ou possibilidade de dano (discriminação, fraude, exposição). Dúvida = tratar como relevante e comunicar.

## Como comunicar
- **ANPD:** formulário de comunicação de incidente no site da ANPD (gov.br/anpd), pelo encarregado. Conteúdo: o que aconteceu, quando soubemos, dados e pessoas afetadas, riscos, medidas tomadas, contato do encarregado.
- **Pessoas afetadas:** e-mail ou mensagem em linguagem simples: o que houve, quais dados, o que a pessoa pode fazer (trocar senha, desconfiar de contatos), o que a igreja já fez e o contato do encarregado.
- Nada de comunicado público sem a decisão do pastor presidente.

## Registro
Todo incidente, mesmo sem risco relevante, entra em `docs/juridico/registro-incidentes.md` (cofre da igreja, se tiver dados pessoais): data, o que houve, dados, decisão sobre comunicar e por quê, medidas, quem conduziu.

## Casos prováveis e a primeira ação
| Caso | Primeira ação |
|---|---|
| Conta de líder invadida | Bloquear a conta e as sessões no painel de acesso; ver o registro de auditoria do que foi acessado |
| Chave ou segredo vazado (R2, banco, e-mail) | Trocar a chave na hora; verificar o acesso nos logs; avisar o encarregado |
| Servidor invadido ou perdido | Isolar, restaurar a cópia de segurança em outro servidor (restauração testada em 01/12/2026) |
| E-mail enviado à pessoa errada | Pedir exclusão ao destinatário; registrar; avaliar o risco |
| Celular de líder perdido | Encerrar as sessões dele no painel; exigir nova verificação em duas etapas |

## Treino
Uma vez por ano, simular um caso (uma conversa de 30 minutos com o encarregado, a suplente e o responsável técnico) e atualizar este plano.
