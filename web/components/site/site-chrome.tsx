import Link from "next/link";

import { Logo } from "@/components/brand/logo";

const NAV = [
  { href: "/cultos", label: "Cultos" },
  { href: "/mer-home", label: "MER HOME" },
  { href: "/mensagens", label: "Mensagens" },
  { href: "/eventos", label: "Eventos" },
];

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 glass border-b border-separator/60">
      <div className="mx-auto flex min-h-12 max-w-5xl flex-wrap items-center justify-between gap-x-4 px-4">
        <Link href="/" className="flex items-center gap-2 headline min-h-[44px]" aria-label="Ministério Estabelecendo o Reino, início">
          <Logo size={24} />
          MER
        </Link>
        <nav aria-label="Principal" className="order-last flex w-full items-center gap-1 overflow-x-auto whitespace-nowrap sm:order-none sm:w-auto sm:gap-3">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className="inline-flex min-h-[44px] items-center px-2 text-text-secondary hover:text-text">
              {item.label}
            </Link>
          ))}
          <Link href="/entrar" className="inline-flex min-h-[44px] items-center px-2 text-accent-text">
            Entrar
          </Link>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-separator/70 px-4 py-8 footnote text-text-secondary">
      <div className="mx-auto flex max-w-5xl flex-wrap justify-between gap-4">
        <p>Ministério Estabelecendo o Reino</p>
        <nav className="flex flex-wrap gap-4" aria-label="Documentos">
          <Link href="/termos" className="hover:underline">
            Termo de uso
          </Link>
          <Link href="/privacidade" className="hover:underline">
            Privacidade
          </Link>
          <a href="mailto:contato@estabelecendooreino.com" className="hover:underline">
            contato@estabelecendooreino.com
          </a>
        </nav>
      </div>
    </footer>
  );
}
