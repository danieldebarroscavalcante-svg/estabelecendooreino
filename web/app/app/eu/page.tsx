"use client";

import { useEffect, useState } from "react";

import { ThemeSwitcher } from "@/components/theme-switcher";
import { Icon } from "@/components/ui/icon";
import { List, ListButton, ListLink, ListRow } from "@/components/ui/list";
import { LargeTitle } from "@/components/ui/nav-bar";
import { api, can, panelSections } from "@/lib/api";
import { ROLE_NAMES } from "@/lib/roles";
import { useSession } from "@/lib/session";

export default function EuPage() {
  const { me } = useSession();
  const [leaving, setLeaving] = useState(false);
  const initials = me.name.split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  const leadership = me.roles.filter((r) => r !== "member" && r !== "visitor");
  const panel = panelSections(me).length > 0;
  const [careCount, setCareCount] = useState(0);
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    api<{ unread: number }>("/me/notifications/count")
      .then((r) => setUnread(r.unread))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    api<{ tasks: unknown[]; alerts: unknown[] }>("/care/my")
      .then((r) => setCareCount(r.tasks.length + r.alerts.length))
      .catch(() => undefined);
  }, []);

  async function logout() {
    setLeaving(true);
    await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    // Full page load: Next.js keeps visited screens hidden in memory, and on a shared phone
    // nothing of the previous person may stay behind.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- a full reload is the point here
    window.location.assign("/entrar");
  }

  return (
    <main className="mx-auto max-w-xl px-4">
      <LargeTitle>Eu</LargeTitle>
      <div className="mt-2 flex items-center gap-4 rounded-card bg-surface p-4 shadow-card">
        <span className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-accent text-on-accent title-2" aria-hidden="true">
          {initials}
        </span>
        <div className="min-w-0">
          <p className="title-2 truncate">{me.name}</p>
          <p className="footnote text-text-secondary truncate">{me.email}</p>
          <p className="footnote text-text-secondary">{me.status}</p>
        </div>
      </div>

      {me.roles_waiting_mfa.length > 0 && (
        <p className="mt-4 rounded-control bg-fill px-4 py-3 footnote">
          Você recebeu a função {me.roles_waiting_mfa.map((r) => ROLE_NAMES[r] ?? r).join(", ")}. Saia e entre de novo para ativar a verificação em duas etapas e usá-la.
        </p>
      )}

      <List>
        <ListLink href="/app/avisos" title="Avisos e notificações" detail={unread > 0 ? String(unread) : undefined} leading={<Icon name="info" />} />
      </List>

      {careCount > 0 && (
        <List header="Cuidado">
          <ListLink href="/painel/cuidado" title="Tarefas de cuidado" subtitle="Pessoas esperando um contato seu" detail={String(careCount)} leading={<Icon name="heart" />} />
        </List>
      )}

      {(leadership.length > 0 || panel) && (
        <List header="Liderança" footer={leadership.length ? `Suas funções: ${leadership.map((r) => ROLE_NAMES[r] ?? r).join(", ")}.` : undefined}>
          {panel && <ListLink href="/painel" title="Painel da gestão" leading={<Icon name="grid" />} />}
        </List>
      )}

      <List header="Cadastro">
        <ListLink href="/app/eu/dados" title="Meus dados" leading={<Icon name="person" />} />
        <ListLink href="/app/eu/familia" title="Minha família" leading={<Icon name="people" />} />
        <ListLink href="/app/eu/mer-home" title="MER HOME" leading={<Icon name="home" />} />
        <ListLink href="/app/eu/ministerios" title="Ministérios" leading={<Icon name="people" />} />
        <ListLink href="/app/escalas" title="Minhas escalas" leading={<Icon name="calendar" />} />
        {can(me, "secretariat.read") && <ListLink href="/app/eu/carteirinha" title="Carteirinha" leading={<Icon name="grid" />} />}
      </List>

      <List header="Conta">
        <ListRow
          title="Verificação em duas etapas"
          subtitle={me.mfa_enabled ? `Ativa · ${me.recovery_codes_left} códigos de recuperação` : "Pedida só para funções de liderança"}
          leading={<Icon name="lock" />}
        />
        <ListLink href="/app/eu/privacidade" title="Privacidade e dados" leading={<Icon name="shield" />} />
      </List>

      <section className="my-6">
        <h2 className="footnote uppercase tracking-[0.02em] text-text-secondary px-4 mb-1.5">Aparência</h2>
        <ThemeSwitcher />
      </section>

      <List header="Sobre">
        <ListLink href="/termos" title="Termo de uso" />
        <ListLink href="/privacidade" title="Política de privacidade" />
      </List>

      <List>
        <ListButton title="Sair" destructive disabled={leaving} onClick={logout} leading={<Icon name="logout" />} />
      </List>
    </main>
  );
}
