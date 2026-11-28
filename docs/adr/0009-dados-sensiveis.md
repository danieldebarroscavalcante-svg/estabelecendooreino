# 0009. Escopo obrigatório e criptografia de campo para dados sensíveis

Status: Aceito · Data: 2026-11-28

## Contexto

Convicção religiosa é dado pessoal sensível (LGPD, art. 5º, II, e art. 11), então o banco inteiro merece esse cuidado. Aconselhamento e oração privada só podem ser vistos por papel pastoral explícito, "nem o administrador técnico". O escopo por ministério e célula precisa valer na camada de dados, não só na interface.

## Decisão

- **Escopo obrigatório:** toda consulta passa por um `ScopedSession` que recebe o contexto do usuário (papéis e escopos) e aplica filtros com `with_loader_criteria` do SQLAlchemy. Consultas sem contexto só existem em tarefas de sistema, marcadas explicitamente e auditadas.
- **Segunda barreira:** Row-Level Security do PostgreSQL nas tabelas pastorais (`counseling_*`, `prayer_request` privado e `pastoral_note`). A API define `app.user_id` e `app.pastoral` por transação.
- **Criptografia de campo:** AES-256-GCM com chave por registro, embrulhada por uma chave mestra (envelope), nos textos de aconselhamento, notas pastorais, pedidos de oração privados, saúde das crianças, documentos e comprovantes. A chave mestra fica num arquivo de segredos da VPS, fora do repositório e fora dos backups.
- **Auditoria de leitura:** toda abertura de registro pastoral ou de saúde gera uma linha em `audit_log`, sem o conteúdo.
- **Assistente de IA (Fase 3):** os módulos marcados como sensíveis ficam fora de qualquer chamada a provedor externo, por uma lista fechada no código.

## Consequências

- A criptografia protege contra vazamento de banco ou de backup. Ela não protege contra quem tem acesso root à VPS em execução, porque esse acesso alcança a chave mestra. Isso é mitigado com acesso SSH restrito a uma pessoa e 2FA, mas não eliminado.
- Campos criptografados não aceitam busca nem ordenação. Títulos e datas dos atendimentos ficam em claro; o conteúdo, não.
- Perder a chave mestra torna os dados pastorais ilegíveis. Uma cópia dela fica guardada offline, fora da VPS, sob responsabilidade do pastor presidente.
