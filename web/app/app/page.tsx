"use client";

import { CheckinCard } from "@/components/services/checkin-card";
import { NextServices } from "@/components/services/next-services";
import { LargeTitle } from "@/components/ui/nav-bar";
import { Card } from "@/components/ui/card";
import { ListLink, List } from "@/components/ui/list";
import { Icon } from "@/components/ui/icon";
import { can } from "@/lib/api";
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
      <CheckinCard />
      <NextServices />
      <Card className="mt-4 reveal">
        <div className="flex gap-3">
          <Icon name="info" className="shrink-0 text-accent-text" />
          <p className="text-text-secondary">
            O app está nos primeiros passos. Já dá para ver a agenda, fazer check-in no culto, usar a carteirinha e cadastrar a família; MER HOME, escalas e contribuições chegam nas próximas etapas.
          </p>
        </div>
      </Card>
      <List header="Atalhos">
        {can(me, "secretariat.read") && <ListLink href="/app/eu/carteirinha" title="Carteirinha" leading={<Icon name="grid" />} />}
        <ListLink href="/app/eu/privacidade" title="Privacidade e dados" leading={<Icon name="shield" />} />
        <ListLink href="https://www.youtube.com/@EstabelecendooReino" external title="Canal no YouTube" leading={<Icon name="play" />} />
      </List>
    </main>
  );
}
