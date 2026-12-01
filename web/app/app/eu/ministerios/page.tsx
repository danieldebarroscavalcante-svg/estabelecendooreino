"use client";

import { useEffect, useState } from "react";

import { Icon } from "@/components/ui/icon";
import { List, ListLink, ListRow } from "@/components/ui/list";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import type { MinistrySummary } from "@/lib/ministries";

type Mine = MinistrySummary & { my_functions: string[] };

/** Where the person serves and in which functions (F1-24). */
export default function MeusMinisteriosPage() {
  const [items, setItems] = useState<Mine[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Mine[]>("/me/ministries")
      .then(setItems)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, []);

  return (
    <>
      <NavBar title="Ministérios" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle subtitle="Onde você serve e em quais funções.">Meus ministérios</LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!items ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : items.length === 0 ? (
          <div className="mt-6 rounded-card bg-surface p-6 text-center shadow-card">
            <Icon name="people" size={36} className="mx-auto text-accent-text" />
            <p className="headline mt-3">Você ainda não serve num ministério</p>
            <p className="footnote text-text-secondary mt-1">Quer servir? Fale com a liderança do ministério ou com a secretaria.</p>
          </div>
        ) : (
          items.map((m) => (
            <List key={m.id} header={m.name} footer={m.description ?? undefined}>
              <ListRow title={m.my_functions.length ? m.my_functions.join(", ") : "Sem função definida"} subtitle="Suas funções" leading={<Icon name="check" />} />
              {m.leaders.length > 0 && <ListRow title={m.leaders.join(", ")} subtitle="Liderança" leading={<Icon name="people" />} />}
              <ListLink href="/app/escalas" title="Minhas escalas" leading={<Icon name="calendar" />} />
            </List>
          ))
        )}
      </main>
    </>
  );
}
