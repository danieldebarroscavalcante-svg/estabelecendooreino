import Link from "next/link";

import { Logo } from "@/components/brand/logo";
import { EventsList } from "@/components/site/events-list";
import { LatestMessages } from "@/components/site/latest-messages";
import { ServicesList } from "@/components/site/services-list";
import { SiteFooter, SiteHeader } from "@/components/site/site-chrome";
import { LinkButton } from "@/components/ui/button";

export default function HomePage() {
  return (
    <>
      <SiteHeader />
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
        <section className="bg-bg-subtle px-4 py-20" aria-labelledby="cultos">
          <div className="mx-auto max-w-5xl">
            <h2 id="cultos" className="title-1 text-center">
              Nosso domingo
            </h2>
            <div className="mt-10">
              <ServicesList />
            </div>
            <p className="mt-6 text-center">
              <Link href="/cultos" className="inline-flex min-h-[44px] items-center text-accent-text">
                Ver todos os horários
              </Link>
            </p>
          </div>
        </section>
        <section className="px-4 py-20" aria-labelledby="eventos">
          <div className="mx-auto max-w-3xl">
            <h2 id="eventos" className="title-1 text-center">
              Próximos eventos
            </h2>
            <div className="mt-8">
              <EventsList limit={3} />
            </div>
          </div>
        </section>
        <section className="bg-bg-subtle px-4 py-20" aria-labelledby="mensagens">
          <div className="mx-auto max-w-3xl">
            <h2 id="mensagens" className="title-1 text-center">
              Mensagens
            </h2>
            <div className="mt-8">
              <LatestMessages />
            </div>
            <p className="mt-6 text-center">
              <Link href="/mensagens" className="inline-flex min-h-[44px] items-center text-accent-text">
                Ver todas as mensagens
              </Link>
            </p>
          </div>
        </section>
        <section className="px-4 py-20 text-center" aria-labelledby="onde">
          <h2 id="onde" className="title-1">Onde estamos</h2>
          <p className="mt-4 text-xl">Rua Clarinia, 35 · Guaianases</p>
          <p className="text-text-secondary">São Paulo, SP · CEP 08460-010</p>
          <LinkButton href="https://www.openstreetmap.org/search?query=Rua%20Clarinia%2C%2035%2C%20Guaianases%2C%20S%C3%A3o%20Paulo" variant="plain" className="mt-4">
            Ver no mapa
          </LinkButton>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
