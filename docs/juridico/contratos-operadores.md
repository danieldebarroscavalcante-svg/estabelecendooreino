# Contratos com operadores (LGPD, art. 39)

Operadores: empresas que tratam dados em nome do MER. Objetivo: ter, para cada uma, o aditivo de proteção de dados (DPA) aceito e guardado.

| Operador | Serviço | Documento | Link | Situação |
|---|---|---|---|---|
| Hostinger | Servidor (VPS, Brasil) e e-mail | DPA (aditivo de tratamento de dados) | https://www.hostinger.com/legal/dpa | Leitura feita em 02/12/2026 (ver abaixo) |
| Cloudflare | R2 (arquivos e cópias de segurança) | Customer DPA | https://www.cloudflare.com/cloudflare-customer-dpa/ | Leitura feita em 02/12/2026 (ver abaixo) |

## O que conferir em cada DPA
1. Faz parte do contrato da conta (aceito ao contratar) ou precisa ser assinado à parte?
2. Cita a LGPD? (O da Hostinger cita.)
3. Trata de: uso só para prestar o serviço, sigilo, medidas de segurança, subprocessadores, devolução/eliminação ao fim e aviso de incidentes.
4. Transferência internacional: a Cloudflare pode guardar dados fora do Brasil. Perguntar ao suporte e ao advogado se vale usar as cláusulas-padrão da ANPD (Res. CD/ANPD nº 19/2024) ou se basta o que o DPA já traz. Como as cópias são criptografadas antes de sair do servidor, o risco é menor.

## Guarda das provas
Salvar em PDF, com data, em `docs/juridico/contratos/` do cofre da igreja (não no GitHub): o DPA vigente de cada operador e a confirmação do aceite.

## Fora do escopo (controladores independentes)
Google, YouTube, banco (Pix) e WhatsApp/Meta usam as próprias políticas e já constam na política de privacidade.

## Resultado da leitura (02/12/2026)

**Hostinger** (DPA, última revisão 27/11/2026)
- Vale automaticamente: é anexo dos Termos de Serviço ("annexed to and supplements our Terms of Service"). Não há assinatura à parte.
- Cita a LGPD e define a Hostinger como operadora; só usa os dados para prestar o serviço, não vende e só entrega a autoridades por obrigação legal.
- Incidente: avisa "sem demora injustificada", **sem prazo em horas**. Por isso o nosso plano de incidentes precisa agir assim que o aviso chegar. O aviso vai para os administradores cadastrados no painel: manter o e-mail de contato atualizado.
- Devolução: os dados são apagados 30 dias após o fim do contrato; exportar antes.
- Subprocessadores: AWS, Google Cloud, Cloudflare, MailChannels, Proofpoint, Anthropic Ireland, spectra tech e Vonage. Não usamos as funções de IA da Hostinger.
- Transferência internacional: traz só cláusulas europeias (UE e Reino Unido). Não traz cláusulas da ANPD. Como o servidor é no Brasil, o risco é baixo; o e-mail pode passar por subprocessadores no exterior.

**Cloudflare** (DPA v6.4, em vigor desde 03/04/2026)
- Vale quando a conta aceita o contrato (Self-Serve Subscription Agreement) ou se concorda com o DPA por outro meio; o DPA diz que quem aceita declara ter poderes para isso. A conferir no painel se há botão para aceitar.
- Cloudflare é operadora, só trata para prestar o serviço, mantém sigilo, avisa incidentes "sem demora injustificada" e ajuda em pedidos de titulares e relatórios de impacto (o cliente paga os custos).
- Subprocessadores: lista em cloudflare.com/gdpr/subprocessors, avisada com 30 dias de antecedência; prazo de 10 dias para objetar.
- Transferência internacional: cláusulas europeias, Data Privacy Framework (EUA) e certificação Global CBPR/PRP. **Não menciona a LGPD nem as cláusulas-padrão da ANPD (Res. 19/2024)**: pergunta ao advogado.
