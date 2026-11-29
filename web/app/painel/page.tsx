"use client";

import Link from "next/link";

import { Card } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { can } from "@/lib/api";
import { PANEL_SECTIONS, ROLE_NAMES } from "@/lib/roles";
import { useSession } from "@/lib/session";

export default function PanelHome() {
  const { me } = useSession();
  const sections = PANEL_SECTIONS.filter((s) => can(me, s.permission));
  return (
    <>
      <h1 className="title-large">Visão geral</h1>
      <p className="text-text-secondary mt-1">
        {me.name} · {me.roles.filter((r) => r !== "member" && r !== "visitor").map((r) => ROLE_NAMES[r] ?? r).join(", ") || "sem função de gestão"}
      </p>
      {me.roles_waiting_mfa.length > 0 && (
        <Notice tone="warning" title="Funções aguardando a verificação em duas etapas" className="mt-6">
          Saia e entre de novo para ativar a verificação e usar: {me.roles_waiting_mfa.map((r) => ROLE_NAMES[r] ?? r).join(", ")}.
        </Notice>
      )}
      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {sections.map((s) => (
          <Link key={s.href} href={s.href} className="group">
            <Card className="h-full transition-transform duration-200 ease-apple group-hover:-translate-y-0.5">
              <Icon name={s.icon} size={28} className="text-accent-text" />
              <h2 className="title-2 mt-3">{s.label}</h2>
            </Card>
          </Link>
        ))}
      </div>
      <p className="footnote text-text-secondary mt-8">Painel de saúde, pessoas, MER HOME, escalas e financeiro chegam nos próximos marcos da Fase 1.</p>
    </>
  );
}
