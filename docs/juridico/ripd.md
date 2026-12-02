# Relatório de Impacto à Proteção de Dados Pessoais (RIPD)

LGPD, art. 38. Sistema de gestão do MER. Rascunho preenchido pelo desenvolvimento; o encarregado e o advogado revisam e assinam.

- **Controlador:** Ministério Estabelecendo o Reino, CNPJ 32.075.447/0001-16
- **Encarregado:** Daniel de Barros Cavalcante
- **Data:** 02/12/2026 (revisar a cada mudança relevante e uma vez por ano)

## 1. Por que fazer
O sistema trata dados sensíveis (participação na igreja revela convicção religiosa; aconselhamento; saúde de crianças) e dados de crianças, em escala de toda a congregação.

## 2. Descrição do tratamento
Ver o registro das operações (`ropa.md`): 13 tratamentos, dos quais os de maior risco são cadastro e participação, aconselhamento pastoral, dados de crianças e contribuições.

## 3. Necessidade e proporcionalidade
- Coleta mínima: CPF é opcional; localização não é gravada; dados de crianças só os necessários ao ministério infantil.
- Bases legais: consentimento específico e destacado (art. 11, I e art. 14, §1º), obrigação legal para contribuições, legítimo interesse só para segurança, sem dados sensíveis.
- Retenção: 12 meses para visitantes e inscritos sem vínculo, com eliminação automática; contribuições por 5 anos sem nome após exclusão; acessos 6 meses.
- Direitos dos titulares: acesso, correção, exclusão, portabilidade e retirada de consentimento pelo app e por privacidade@.

## 4. Riscos e medidas
| # | Risco | Probabilidade | Impacto | Medidas existentes | Risco residual |
|---|---|---|---|---|---|
| 1 | Acesso indevido por líder além do seu grupo | Média | Alto | Escopo por papel, auditoria, verificação em duas etapas, compromisso de confidencialidade, treinamento | Baixo |
| 2 | Vazamento de aconselhamento e pedidos de oração | Baixa | Muito alto | Criptografia no banco, acesso só pastoral, nunca enviados a IA | Baixo |
| 3 | Invasão da conta de um usuário | Média | Médio | Login por código ou Google, sem senha, 2FA para líderes, aviso de acesso | Baixo |
| 4 | Vazamento por perda do servidor ou das cópias | Baixa | Alto | Cópias criptografadas (age) no R2, chave offline com o pastor presidente, restauração testada | Baixo |
| 5 | Imagem ou dado de criança exposto | Baixa | Alto | Consentimento do responsável, saúde só para equipe infantil, aviso de filmagem | Baixo |
| 6 | Guarda além do necessário | Média | Médio | Rotina de eliminação automática em 12 meses, anonimização | Baixo |
| 7 | Dados fora do sistema (planilhas, WhatsApp) | Média | Médio | Compromisso proíbe cópias; ROPA confirma que não há cadastros fora do app | Médio, monitorar no treinamento |
| 8 | Transferência internacional (Cloudflare) | Baixa | Médio | Cópias criptografadas antes de sair; DPA com cláusulas; conferência com advogado | Baixo |
| 9 | Demora em responder incidente ou pedido de titular | Média | Médio | Plano de incidentes, procedimento de pedidos, caixa monitorada todo dia útil | Baixo |

## 5. Conclusão
Com as medidas acima, o risco residual é aceitável. Pontos de atenção: cópias paralelas feitas por líderes (risco 7) e conferência das cláusulas da Cloudflare (risco 8).

Aprovação:

______________________________   Data: ____________
Pastor presidente

______________________________   Data: ____________
Encarregado
