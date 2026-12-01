"use client";

import { ContentHome } from "@/components/content/home-cards";
import { CheckinCard } from "@/components/services/checkin-card";
import { NextServices } from "@/components/services/next-services";
import { LargeTitle } from "@/components/ui/nav-bar";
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
      <ContentHome />
      <NextServices />
      <List header="Atalhos">
        {can(me, "secretariat.read") && <ListLink href="/app/eu/carteirinha" title="Carteirinha" leading={<Icon name="grid" />} />}
        <ListLink href="/app/eu/privacidade" title="Privacidade e dados" leading={<Icon name="shield" />} />
        <ListLink href="https://www.youtube.com/@EstabelecendooReino" external title="Canal no YouTube" leading={<Icon name="play" />} />
      </List>
    </main>
  );
}
