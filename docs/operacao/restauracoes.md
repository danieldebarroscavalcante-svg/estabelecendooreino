# Testes de restauração

Um teste por mês, na homologação, num banco temporário que o próprio script apaga ([implantação, passo 7](implantacao.md#7-backups)). Anote cada teste aqui, mais recente primeiro.

| Data | Backup restaurado | Pessoas | Contas | Auditoria | Duração | Quem | Resultado |
|---|---|---|---|---|---|---|---|
| 01/12/2026 | `hml/mer-hml-20261201T214356Z.dump.age` (homologação, R2 real) | 2 | 1 | 23 | 2 s | Pastor presidente, guiado por Claude Code | Primeiro teste com o R2 real: backup enviado, baixado, decifrado com a chave privada do age (guardada no gerenciador de senhas), restaurado num banco temporário e apagado. A chave privada foi colocada na VPS só durante o teste e apagada com `shred`. |
| 29/11/2026 | `prod/mer-prod-20261129T013449Z.dump.age` (dados fictícios) | 2 | 2 | 9 | 1 s | Claude Code | Validação dos scripts em desenvolvimento, com pasta local no lugar do R2. Backup criptografado com age, restaurado num banco temporário e apagado. O primeiro teste com o R2 real fica para depois da implantação. |
