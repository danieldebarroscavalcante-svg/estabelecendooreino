# Testes de restauração

Um teste por mês, na homologação, num banco temporário que o próprio script apaga ([implantação, passo 7](implantacao.md#7-backups)). Anote cada teste aqui, mais recente primeiro.

| Data | Backup restaurado | Pessoas | Contas | Auditoria | Duração | Quem | Resultado |
|---|---|---|---|---|---|---|---|
| 29/11/2026 | `prod/mer-prod-20261129T013449Z.dump.age` (dados fictícios) | 2 | 2 | 9 | 1 s | Claude Code | Validação dos scripts em desenvolvimento, com pasta local no lugar do R2. Backup criptografado com age, restaurado num banco temporário e apagado. O primeiro teste com o R2 real fica para depois da implantação. |
