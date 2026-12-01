import Link from "next/link";

import { Logo } from "@/components/brand/logo";
import { LinkButton } from "@/components/ui/button";

// Facts from Phase 0. The church's own texts for the site arrive in milestone M7.
const SUNDAY = [
  { time: "8h", title: "Estudo Bíblico" },
  { time: "9h", title: "Café" },
  { time: "10h", title: "Culto" },
];

export default function HomePage() {
  return (
    <>
      <header className="sticky top-0 z-30 glass border-b border-separator/60">
        <div className="mx-auto flex h-12 max-w-5xl items-center justify-between px-4">
          <Link href="/" className="flex items-center gap-2 headline" aria-label="Ministério Estabelecendo o Reino, início">
            <Logo size={24} />
            MER
          </Link>
          <Link href="/entrar" className="text-accent-text min-h-[44px] inline-flex items-center">
            Entrar
          </Link>
        </div>
      </header>
      <main>
        <section className="px-4 pt-16 pb-20 text-center">
          <Logo size={96} className="mx-auto reveal" />
          <h1 className="title-hero mt-8 reveal">Estabelecendo o Reino</h1>
          <p className="mx-auto mt-4 max-w-xl text-xl text-text-secondary reveal">Ministério Estabelecendo o Reino · Guaianases, São Paulo</p>
          <div className="mt-8 flex flex-wrap justify-center gap-3 reveal">
            <LinkButton href="/entrar" size="large">
              Entrar no app
            </LinkButton>
            <LinkButton href="https://www.youtube.com/@EstabelecendooReino" variant="secondary" size="large">
              Assistir no YouTube
            </LinkButton>
            <LinkButton href="/mer-home" variant="secondary" size="large">
              Encontre um MER HOME
            </LinkButton>
            <LinkButton href="/visitante" variant="secondary" size="large">
              Sou visitante
            </LinkButton>
          </div>
        </section>
        <section className="bg-bg-subtle px-4 py-20">
          <div className="mx-auto max-w-5xl">
            <h2 className="title-1 text-center">Nosso domingo</h2>
            <div className="mt-10 grid gap-4 md:grid-cols-3">
              {SUNDAY.map((item) => (
                <div key={item.title} className="reveal-on-scroll rounded-card bg-surface p-7 shadow-card">
                  <p className="title-large text-accent-text tabular-nums">{item.time}</p>
                  <h3 className="title-2 mt-3">{item.title}</h3>
                </div>
              ))}
            </div>
          </div>
        </section>
        <section className="px-4 py-20 text-center">
          <h2 className="title-1">Onde estamos</h2>
          <p className="mt-4 text-xl">Rua Clarinia, 35 · Guaianases</p>
          <p className="text-text-secondary">São Paulo, SP · CEP 08460-010</p>
          <LinkButton href="https://www.openstreetmap.org/search?query=Rua%20Clarinia%2C%2035%2C%20Guaianases%2C%20S%C3%A3o%20Paulo" variant="plain" className="mt-4">
            Ver no mapa
          </LinkButton>
        </section>
      </main>
      <footer className="border-t border-separator/70 px-4 py-8 footnote text-text-secondary">
        <div className="mx-auto flex max-w-5xl flex-wrap justify-between gap-4">
          <p>Ministério Estabelecendo o Reino</p>
          <nav className="flex gap-4" aria-label="Documentos">
            <Link href="/termos" className="hover:underline">Termo de uso</Link>
            <Link href="/privacidade" className="hover:underline">Privacidade</Link>
            <a href="mailto:contato@estabelecendooreino.com" className="hover:underline">contato@estabelecendooreino.com</a>
          </nav>
        </div>
      </footer>
    </>
  );
}
