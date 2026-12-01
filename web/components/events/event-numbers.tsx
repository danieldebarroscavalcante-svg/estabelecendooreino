"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";

type Count = { label: string; people: number };
type Stats = {
  capacity: number;
  registration_limit: number;
  registered: number;
  present: number;
  cancelled: number;
  orders: number;
  priority: number;
  by_age: Count[];
  by_day: Count[];
  by_source: Count[];
  waitlist: Count[];
  emails_not_sent: number;
};
type Broadcast = { id: number; kind: "confirm" | "tomorrow"; status: "running" | "done"; requested_by: string; total: number; sent: number; failed: number; created_at: string };

const KIND_LABEL = { confirm: "Faltam poucos dias", tomorrow: "É amanhã!" };

/** Numbers of the event and the reminders (ported from EVENTMER's "Números e lembretes"). */
export function EventNumbers({ slug, canSend, showReminders }: { slug: string; canSend: boolean; showReminders: boolean }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [broadcasts, setBroadcasts] = useState<{ recipients: number; items: Broadcast[] } | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const load = useCallback(() => {
    api<Stats>(`/events/${slug}/stats`)
      .then(setStats)
      .catch(() => undefined);
    if (showReminders)
      api<{ recipients: number; items: Broadcast[] }>(`/events/${slug}/broadcasts`)
        .then(setBroadcasts)
        .catch(() => undefined);
  }, [slug, showReminders]);
  useEffect(() => {
    load();
  }, [load]);

  // While a reminder is going out, refresh its progress.
  const running = broadcasts?.items.some((b) => b.status === "running");
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [running, load]);

  async function send(kind: "confirm" | "tomorrow") {
    if (!broadcasts) return;
    if (!window.confirm(`Enviar “${KIND_LABEL[kind]}” para ${broadcasts.recipients} inscrições, com os QR Codes?`)) return;
    setNotice(null);
    try {
      await api(`/events/${slug}/broadcasts`, { method: "POST", body: { kind } });
      setNotice({ tone: "success", text: "Envio começou. O progresso aparece abaixo." });
      load();
    } catch (e) {
      setNotice({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível enviar." });
    }
  }

  if (!stats) {
    return (
      <div className="grid place-items-center py-12 text-text-secondary">
        <Spinner />
      </div>
    );
  }
  const tiles: [string, string | number][] = [
    ["Inscritos", `${stats.registered} de ${stats.registration_limit}`],
    ["Presentes", stats.present],
    ["Inscrições (famílias)", stats.orders],
    ["Atendimento prioritário", stats.priority],
    ["Cancelados", stats.cancelled],
    ["Lugares", stats.capacity],
  ];
  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-2 gap-3 md:grid-cols-3">
        {tiles.map(([label, value]) => (
          <div key={label} className="rounded-card bg-surface p-4 shadow-card">
            <dt className="footnote text-text-secondary">{label}</dt>
            <dd className="title-2 tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      {stats.emails_not_sent > 0 && (
        <Notice tone="warning" title={`${stats.emails_not_sent} ingresso(s) ainda não saíram por e-mail`}>
          O sistema tenta de novo sozinho. Se continuar, reenvie em Inscritos.
        </Notice>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        <Breakdown title="Por faixa etária" rows={stats.by_age} />
        <Breakdown title="Por origem" rows={stats.by_source} />
        <Breakdown title="Inscrições por dia" rows={stats.by_day} />
        {stats.waitlist.length > 0 && <Breakdown title="Lista de espera" rows={stats.waitlist} />}
      </div>

      {showReminders && broadcasts && (
        <section className="rounded-card bg-surface p-5 shadow-card">
          <h2 className="title-3">Lembretes</h2>
          <p className="footnote text-text-secondary mt-1">
            Vão para as {broadcasts.recipients} inscrições ativas, com os QR Codes de novo. Inscrições de teste não recebem. Os textos ficam em Mensagens.
          </p>
          {notice && <Notice tone={notice.tone} title={notice.text} className="mt-3" />}
          {canSend && (
            <div className="mt-4 flex flex-wrap gap-2">
              <Button variant="secondary" disabled={running || broadcasts.recipients === 0} onClick={() => send("confirm")}>
                Faltam poucos dias
              </Button>
              <Button variant="secondary" disabled={running || broadcasts.recipients === 0} onClick={() => send("tomorrow")}>
                É amanhã!
              </Button>
            </div>
          )}
          {broadcasts.items.length > 0 && (
            <ul className="mt-4 divide-y divide-separator/70">
              {broadcasts.items.map((b) => (
                <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
                  <span>
                    {KIND_LABEL[b.kind]}
                    <span className="block footnote text-text-secondary">
                      {b.requested_by} · {new Date(b.created_at).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}
                    </span>
                  </span>
                  <span className="footnote tabular-nums">
                    {b.status === "running" ? "Enviando… " : ""}
                    {b.sent} de {b.total} enviados{b.failed > 0 && <span className="text-danger"> · {b.failed} falharam</span>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}

function Breakdown({ title, rows }: { title: string; rows: Count[] }) {
  const max = Math.max(1, ...rows.map((r) => r.people));
  return (
    <section className="rounded-card bg-surface p-4 shadow-card">
      <h3 className="headline">{title}</h3>
      {rows.length === 0 ? (
        <p className="footnote text-text-secondary mt-2">Sem dados ainda.</p>
      ) : (
        <ul className="mt-2 space-y-2">
          {rows.map((r) => (
            <li key={r.label}>
              <div className="flex justify-between footnote">
                <span>{r.label}</span>
                <span className="tabular-nums">{r.people}</span>
              </div>
              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-fill" aria-hidden="true">
                <div className="h-full rounded-full bg-accent" style={{ width: `${(r.people / max) * 100}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
