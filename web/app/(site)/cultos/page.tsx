import type { Metadata } from "next";

import { ServicesList } from "@/components/site/services-list";
import { LinkButton } from "@/components/ui/button";

export const metadata: Metadata = { title: "Cultos", description: "Horários dos cultos e encontros do Ministério Estabelecendo o Reino, em Guaianases, São Paulo." };

export default function CultosPage() {
  return (
    <>
      <h1 className="title-1">Cultos e encontros</h1>
      <p className="mt-2 text-text-secondary">Rua Clarinia, 35 · Guaianases, São Paulo. Venha como você está, a casa é sua.</p>
      <div className="mt-8">
        <ServicesList />
      </div>
      <div className="mt-10 flex flex-wrap gap-3">
        <LinkButton href="/visitante" size="large">
          Sou visitante
        </LinkButton>
        <LinkButton href="https://www.youtube.com/@EstabelecendooReino" variant="secondary" size="large">
          Assistir no YouTube
        </LinkButton>
      </div>
    </>
  );
}
