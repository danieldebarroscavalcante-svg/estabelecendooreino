import type { Metadata } from "next";

import { EventsList } from "@/components/site/events-list";

export const metadata: Metadata = { title: "Eventos", description: "Próximos eventos do Ministério Estabelecendo o Reino. Inscrição e ingresso pelo site." };

export default function EventosPage() {
  return (
    <>
      <h1 className="title-1">Eventos</h1>
      <p className="mt-2 text-text-secondary">Inscreva-se e receba seu ingresso por e-mail.</p>
      <div className="mt-8">
        <EventsList />
      </div>
    </>
  );
}
