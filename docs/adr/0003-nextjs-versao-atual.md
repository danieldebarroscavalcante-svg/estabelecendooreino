# 0003. Next.js 16 no lugar do 14

Status: Aceito (pergunta 26) · Data: 2026-11-28

## Contexto

O prompt fixava Next.js 14 para casar com o EVENTMER, que está em `next@14.2.35` e React 18. Em 28/11/2026, a versão estável do Next.js é a 16.4.6 e a do React é a 19.3.1 (`npm view`). A linha 14 parou na 14.2.35, e um projeto novo nela já nasceria defasado. As telas do EVENTMER serão refeitas no novo design system de qualquer forma.

## Decisão

- `web/` em Next.js 16 (App Router, TypeScript estrito), React 19 e Tailwind CSS na versão atual.
- Componentes do EVENTMER entram reescritos sobre o design system novo; a lógica (leitor de QR, formulários, chamadas à API) é aproveitada.
- Next.js e API ficam no mesmo domínio: o Caddy entrega `/api/v1/*` à API e o resto ao Next.js. Isso mantém o cookie de sessão válido para os dois e dispensa CORS, como no EVENTMER, mas sem o repasse passar pelo Next.js.
- A versão maior do Next.js é revista a cada 6 meses, num ADR quando houver salto.

## Consequências

- APIs assíncronas do Next.js 15+ (`params`, `cookies()`) exigem ajustes no código copiado do EVENTMER.
- O código do EVENTMER não roda "como está" no `web/`; isso já era esperado com a troca de design system.
