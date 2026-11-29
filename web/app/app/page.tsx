"use client";

import { LargeTitle } from "@/components/ui/nav-bar";
import { Card } from "@/components/ui/card";
import { ListLink, List } from "@/components/ui/list";
import { Icon } from "@/components/ui/icon";
import { useSession } from "@/lib/session";

function greeting(): string {
  const hour = new Date().getHours();
  return hour < 12 ? "Bom dia" : hour < 18 ? "Boa tarde" : "Boa noite";
}

export default function InicioPage() {
  const { me } = useSession();
  const first = me.name.split(" ")[0];
  return (
    <main className="mx-auto max-w-xl px-4">
      <LargeTitle subtitle="Ministério Estabelecendo o Reino">
        {greeting()}, {first}
      </LargeTitle>
      <Card className="mt-4 reveal">
        <p className="caption uppercase tracking-wider text-accent-text font-semibold">Domingo</p>
        <ul className="mt-3 space-y-3">
          {[
            ["8h", "Estudo Bíblico"],
            ["9h", "Café"],
            ["10h", "Culto"],
          ].map(([time, label]) => (
            <li key={label} className="flex items-baseline gap-4">
              <span className="title-2 w-12 tabular-nums">{time}</span>
              <span>{label}</span>
            </li>
          ))}
        </ul>
        <p className="footnote text-text-secondary mt-4">Rua Clarinia, 35 · Guaianases · São Paulo</p>
      </Card>
      <Card className="mt-4 reveal">
        <div className="flex gap-3">
          <Icon name="info" className="shrink-0 text-accent-text" />
          <p className="text-text-secondary">
            O app está nos primeiros passos. Agora você já entra com segurança e cuida da sua privacidade; agenda, MER HOME, escalas e contribuições chegam nas próximas etapas.
          </p>
        </div>
      </Card>
      <List header="Atalhos">
        <ListLink href="/app/eu/privacidade" title="Privacidade e dados" leading={<Icon name="shield" />} />
        <ListLink href="https://www.youtube.com/@EstabelecendooReino" external title="Canal no YouTube" leading={<Icon name="play" />} />
      </List>
    </main>
  );
}
