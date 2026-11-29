# MER · web

Next.js 16 (App Router, React 19, Tailwind 4): site público, app do membro (PWA), painel da gestão e recepção, num só app.

```bash
npm install
npm run dev        # http://localhost:3000, repassa /api/v1 para a API em http://127.0.0.1:8000
npm run lint
npm run typecheck
npm test           # contraste WCAG AA dos tokens do design system
npm run build
```

- Design system: tokens em `app/globals.css`, componentes em `components/ui/`, guia vivo em `/design`.
- Sessão: cookies httpOnly da API no mesmo domínio; nenhum token passa pelo JavaScript.
- Em produção o Caddy entrega `/api/v1` direto à API ([ADR 0003](../docs/adr/0003-nextjs-versao-atual.md)).
