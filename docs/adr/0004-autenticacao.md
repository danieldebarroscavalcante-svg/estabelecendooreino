# 0004. Login sem senha, Google na Fase 1, Apple na Fase 2, 2FA na gestão

Status: Aceito (pergunta 27) · Data: 2026-11-28

## Contexto

O prompt pede link mágico ou código por e-mail, Google, Apple e 2FA obrigatório para a gestão. O login com Apple exige a conta de desenvolvedor da Apple (US$ 99/ano), que a igreja ainda não tem. O EVENTMER já tem JWT de acesso (15 min), refresh rotativo com hash no banco em cookie `httpOnly`, bcrypt, convite por token assinado e o "código da recepção" para voluntários sem conta.

## Decisão

- **Fase 1:** código de 6 dígitos ou link mágico por e-mail (validade de 10 min, uso único, limite de tentativas) e login com Google (OpenID Connect).
- **Fase 2:** login com Apple, junto com os apps nas lojas.
- **Sessão:** reaproveita o desenho do EVENTMER, com JWT curto e refresh rotativo em cookie `httpOnly`, `Secure`, `SameSite=Lax`. No app nativo, o refresh fica no armazenamento seguro do aparelho.
- **2FA:** TOTP (aplicativo autenticador) obrigatório para quem tem papel de gestão, com códigos de recuperação. Quem ganha um papel de gestão é obrigado a configurar o 2FA no próximo login.
- **Senha:** não existe para membros. A senha do painel do EVENTMER é descontinuada na troca, e a equipe passa a entrar por e-mail e 2FA.
- **Voluntário sem conta:** o código da recepção do EVENTMER continua valendo só para check-in de eventos e de Kids.
- Uma pessoa (`person`) pode ter no máximo uma conta (`user_account`). Vínculos com Google e Apple ficam em `auth_identity`.

## Consequências

- Não há senha de membro para vazar ou recuperar. O e-mail vira o canal crítico, e por isso o provedor de e-mail precisa ser confiável ([ADR 0010](0010-email-transacional.md)).
- Membros sem e-mail (idosos, crianças) existem como pessoa sem conta, gerenciados pela família ou pela secretaria.
