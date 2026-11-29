"use client";

import { TabBar, type Tab } from "@/components/ui/tab-bar";
import { SessionGate } from "@/lib/session";

const TABS: Tab[] = [
  { href: "/app", label: "Início", icon: "home" },
  { href: "/app/agenda", label: "Agenda", icon: "calendar" },
  { href: "/app/conteudo", label: "Conteúdo", icon: "play" },
  { href: "/app/contribuir", label: "Contribuir", icon: "heart" },
  { href: "/app/eu", label: "Eu", icon: "person" },
];

export default function MemberAppLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionGate>
      <div className="min-h-dvh bg-bg-subtle pb-[calc(60px+env(safe-area-inset-bottom))]">{children}</div>
      <TabBar tabs={TABS} root="/app" />
    </SessionGate>
  );
}
