"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { EventMessages } from "@/components/events/event-messages";
import { EventNumbers } from "@/components/events/event-numbers";
import { EventTeam } from "@/components/events/event-team";
import { EventTest } from "@/components/events/event-test";
import { Button } from "@/components/ui/button";
import { SelectField, TextArea, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import {
  AGE_LABEL,
  eventWhen,
  fromLocalInput,
  STATUS_LABEL,
  TICKET_STATUS,
  toLocalInput,
  WAITLIST_STATUS,
  type EventSettings,
  type EventStatus,
  type Registration,
  type WaitlistRow,
} from "@/lib/events";

type Tab = "config" | "numeros" | "inscritos" | "espera" | "mensagens" | "equipe" | "teste" | "recepcao";

/** One event: settings and quotas, registrations, waiting list and reception (F1-27). */
export default function EventoPage() {
  const { slug } = useParams<{ slug: string }>();
  const [event, setEvent] = useState<EventSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("config");

  const load = useCallback(
    () =>
      api<EventSettings>(`/events/${slug}`)
        .then(setEvent)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [slug],
  );
  useEffect(() => {
    load();
  }, [load]);

  const tabs: { value: Tab; label: string }[] = [
    { value: "config", label: "Configurações" },
    { value: "numeros", label: event?.can_view_people ? "Números e lembretes" : "Números" },
  ];
  if (event?.can_view_people)
    tabs.push(
      { value: "inscritos", label: "Inscritos" },
      { value: "espera", label: "Lista de espera" },
      { value: "mensagens", label: "Mensagens" },
      { value: "teste", label: "Teste geral" },
      { value: "recepcao", label: "Recepção" },
    );
  if (event?.can_edit) tabs.splice(tabs.length - 1, 0, { value: "equipe", label: "Equipe" });

  return (
    <>
      <Link href="/painel/eventos" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Eventos
      </Link>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!event ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="title-large">{event.title}</h1>
              <p className="text-text-secondary mt-1">
                {eventWhen(event.starts_at)} · {STATUS_LABEL[event.status]}
                {event.ministry && ` · ${event.ministry}`}
              </p>
            </div>
            {event.status !== "draft" && (
              <a href={`/e/${event.slug}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-accent-text">
                Página pública
                <Icon name="external" size={16} />
              </a>
            )}
          </div>
          {event.level === "recepcao" && (
            <Notice tone="info" title="Você está na recepção deste evento" className="mt-6">
              <a href={`/recepcao/evento/${event.slug}`} className="text-accent-text underline-offset-4 hover:underline">
                Abrir a tela da porta
              </a>{" "}
              para ler os QR Codes e buscar pelo nome.
            </Notice>
          )}
          <dl className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            {[
              ["Inscrições", `${event.registered} de ${event.registration_limit}`],
              ["Lugares", event.capacity],
              ["Entrada gratuita", `${event.general.issued} de ${event.general.quantity}`],
              ["Prioridade", `${event.priority.issued} de ${event.priority.quantity}`],
            ].map(([label, value]) => (
              <div key={label} className="rounded-card bg-surface p-4 shadow-card">
                <dt className="footnote text-text-secondary">{label}</dt>
                <dd className="title-2 tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
          <div role="tablist" aria-label="Seção do evento" className="-mx-4 mt-6 flex gap-1.5 overflow-x-auto px-4 pb-1">
            {tabs.map((t) => (
              <button
                key={t.value}
                type="button"
                role="tab"
                aria-selected={tab === t.value}
                onClick={() => setTab(t.value)}
                className={cn("min-h-[40px] shrink-0 whitespace-nowrap rounded-full px-4", tab === t.value ? "bg-text text-bg font-semibold" : "bg-fill text-text")}
              >
                {t.label}
              </button>
            ))}
          </div>
          <div className="mt-6">
            {tab === "config" && <Settings event={event} onSaved={setEvent} />}
            {tab === "inscritos" && <Registrations slug={slug} canCancel={event.can_edit} />}
            {tab === "espera" && <Waitlist slug={slug} canNotify={event.can_edit} />}
            {tab === "recepcao" && <Reception slug={slug} canChange={event.can_edit} />}
            {tab === "numeros" && <EventNumbers slug={slug} canSend={event.can_edit} showReminders={event.can_view_people} />}
            {tab === "mensagens" && <EventMessages slug={slug} canEdit={event.can_edit} />}
            {tab === "equipe" && <EventTeam slug={slug} />}
            {tab === "teste" && <EventTest slug={slug} canEdit={event.can_edit} />}
          </div>
        </>
      )}
    </>
  );
}

function Settings({ event, onSaved }: { event: EventSettings; onSaved: (e: EventSettings) => void }) {
  const [form, setForm] = useState(() => ({
    title: event.title,
    subtitle: event.subtitle ?? "",
    status: event.status,
    starts_at: toLocalInput(event.starts_at),
    doors_open_at: toLocalInput(event.doors_open_at),
    capacity: String(event.capacity),
    overbooking_percent: String(event.overbooking_percent),
    max_tickets_per_order: String(event.max_tickets_per_order),
    priority_quota: String(event.priority_quota),
    venue_name: event.venue_name ?? "",
    venue_address: event.venue_address ?? "",
    description: event.description ?? "",
  }));
  const [quotas, setQuotas] = useState(event.reserved_quotas.map((q) => ({ id: q.id as string | null, name: q.name, quantity: String(q.quantity), issued: q.issued })));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const disabled = !event.can_edit;

  function set<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm((f) => ({ ...f, [key]: value }));
    setSaved(false);
  }

  const capacity = Number(form.capacity) || 0;
  const limit = capacity + Math.floor((capacity * (Number(form.overbooking_percent) || 0)) / 100);
  const reserved = quotas.reduce((sum, q) => sum + (Number(q.quantity) || 0), 0);
  const general = limit - (Number(form.priority_quota) || 0) - reserved;

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const body = {
        ...form,
        starts_at: fromLocalInput(form.starts_at),
        doors_open_at: fromLocalInput(form.doors_open_at),
        capacity,
        overbooking_percent: Number(form.overbooking_percent) || 0,
        max_tickets_per_order: Number(form.max_tickets_per_order) || 1,
        priority_quota: Number(form.priority_quota) || 0,
        reserved_quotas: quotas.map((q) => ({ id: q.id, name: q.name, quantity: Number(q.quantity) || 0 })),
      };
      onSaved(await api<EventSettings>(`/events/${event.slug}`, { method: "PUT", body }));
      setSaved(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="space-y-4 rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Evento</h2>
        <TextField label="Nome" value={form.title} disabled={disabled} onChange={(e) => set("title", e.target.value)} />
        <TextField label="Tema" hint="Opcional" value={form.subtitle} disabled={disabled} onChange={(e) => set("subtitle", e.target.value)} />
        <SelectField label="Situação" value={form.status} disabled={disabled} onChange={(e) => set("status", e.target.value as EventStatus)}>
          {(Object.keys(STATUS_LABEL) as EventStatus[]).map((s) => (
            <option key={s} value={s}>
              {STATUS_LABEL[s]}
            </option>
          ))}
        </SelectField>
        <div className="grid grid-cols-2 gap-3">
          <TextField label="Início" type="datetime-local" value={form.starts_at} disabled={disabled} onChange={(e) => set("starts_at", e.target.value)} />
          <TextField label="Portas abrem" type="datetime-local" value={form.doors_open_at} disabled={disabled} onChange={(e) => set("doors_open_at", e.target.value)} />
        </div>
        <TextField label="Local" value={form.venue_name} disabled={disabled} onChange={(e) => set("venue_name", e.target.value)} />
        <TextField label="Endereço" value={form.venue_address} disabled={disabled} onChange={(e) => set("venue_address", e.target.value)} />
        <TextArea label="Descrição" hint="Aparece na página pública" value={form.description} disabled={disabled} onChange={(e) => set("description", e.target.value)} />
      </section>

      <section className="space-y-4 rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Lugares e cotas</h2>
        <div className="grid grid-cols-2 gap-3">
          <TextField label="Lugares" type="number" min={1} value={form.capacity} disabled={disabled} onChange={(e) => set("capacity", e.target.value)} />
          <TextField label="Margem (%)" hint="Inscrições a mais, para cobrir faltas" type="number" min={0} max={100} value={form.overbooking_percent} disabled={disabled} onChange={(e) => set("overbooking_percent", e.target.value)} />
          <TextField label="Máx. por inscrição" type="number" min={1} max={20} value={form.max_tickets_per_order} disabled={disabled} onChange={(e) => set("max_tickets_per_order", e.target.value)} />
          <TextField label="Cota de prioridade" hint="PCD, idosos, gestantes" type="number" min={0} value={form.priority_quota} disabled={disabled} onChange={(e) => set("priority_quota", e.target.value)} />
        </div>
        <div>
          <p className="footnote font-medium text-text-secondary px-1">Cotas reservadas</p>
          <p className="footnote text-text-secondary px-1">Ficam fora da inscrição pública: coral, equipe, convidados.</p>
          <ul className="mt-2 space-y-2">
            {quotas.map((q, i) => (
              <li key={q.id ?? `novo-${i}`} className="flex items-end gap-2">
                <TextField label="Nome" value={q.name} disabled={disabled} onChange={(e) => setQuotas((list) => list.map((x, n) => (n === i ? { ...x, name: e.target.value } : x)))} className="flex-1" />
                <TextField label="Qtd." type="number" min={q.issued} value={q.quantity} disabled={disabled} onChange={(e) => setQuotas((list) => list.map((x, n) => (n === i ? { ...x, quantity: e.target.value } : x)))} className="w-24" />
                {!disabled && q.issued === 0 && (
                  <Button size="small" variant="plain" className="mb-1.5 text-danger" aria-label={`Remover cota ${q.name}`} onClick={() => setQuotas((list) => list.filter((_, n) => n !== i))}>
                    <Icon name="close" size={18} />
                  </Button>
                )}
              </li>
            ))}
          </ul>
          {!disabled && (
            <Button size="small" variant="plain" className="mt-1" onClick={() => setQuotas((list) => [...list, { id: null, name: "", quantity: "0", issued: 0 }])}>
              <Icon name="plus" size={16} />
              Cota reservada
            </Button>
          )}
        </div>
        <div className={cn("rounded-control px-4 py-3 footnote", general < 0 ? "bg-danger/10 text-danger" : "bg-fill")}>
          Total aceito: <strong>{limit}</strong> · entrada gratuita: <strong>{general}</strong> · prioridade: <strong>{Number(form.priority_quota) || 0}</strong> · reservadas: <strong>{reserved}</strong>
        </div>
      </section>

      {!disabled && (
        <div className="lg:col-span-2 flex flex-wrap items-center gap-3">
          <Button loading={busy} onClick={save} disabled={general < 0 || capacity < 1}>
            Salvar
          </Button>
          {saved && <span className="footnote text-success">Salvo</span>}
          {error && <Notice tone="error" title={error} className="w-full" />}
        </div>
      )}
    </div>
  );
}

function Registrations({ slug, canCancel }: { slug: string; canCancel: boolean }) {
  const [rows, setRows] = useState<Registration[] | null>(null);
  const [query, setQuery] = useState("");
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const load = useCallback(
    () =>
      api<Registration[]>(`/events/${slug}/registrations`)
        .then(setRows)
        .catch(() => setRows([])),
    [slug],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function act(promise: Promise<unknown>, ok: string) {
    setMessage(null);
    try {
      await promise;
      setMessage({ tone: "success", text: ok });
      await load();
    } catch (e) {
      setMessage({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível concluir." });
    }
  }

  const q = query.trim().toLowerCase();
  const shown = (rows ?? []).filter((r) => !q || [r.buyer_name, r.buyer_email, r.code, ...r.tickets.map((t) => t.attendee_name)].some((v) => v.toLowerCase().includes(q)));
  return (
    <section>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-full max-w-sm">
          <SearchField value={query} onChange={setQuery} placeholder="Nome, e-mail ou código" label="Buscar inscrição" />
        </div>
        <a href={`/api/v1/events/${slug}/attendees.csv`} className="inline-flex items-center gap-1.5 text-accent-text">
          <Icon name="download" size={18} />
          Planilha
        </a>
      </div>
      {message && <Notice tone={message.tone} title={message.text} className="mt-4" />}
      {!rows ? (
        <div className="grid place-items-center py-12 text-text-secondary">
          <Spinner />
        </div>
      ) : (
        <ul className="mt-4 space-y-3">
          {shown.map((r) => (
            <li key={r.code} className={cn("rounded-card bg-surface p-4 shadow-card", r.status === "cancelled" && "opacity-70")}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="headline">
                    {r.buyer_name}
                    {r.is_test && <span className="ml-2 rounded-full bg-fill px-2 py-0.5 footnote">teste</span>}
                    {r.status === "cancelled" && <span className="ml-2 rounded-full bg-danger/15 px-2 py-0.5 footnote text-danger">cancelada</span>}
                  </p>
                  <p className="footnote text-text-secondary">
                    <span className="font-mono">{r.code}</span> · {r.buyer_email}
                    {r.buyer_phone && ` · ${r.buyer_phone}`} · {new Date(r.created_at).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}
                  </p>
                </div>
                {r.status === "confirmed" && (
                  <div className="flex gap-2">
                    <Button size="small" variant="secondary" onClick={() => act(api(`/events/${slug}/registrations/${r.code}/resend`, { method: "POST" }), `Ingresso reenviado para ${r.buyer_email}.`)}>
                      Reenviar
                    </Button>
                    {canCancel && (
                      <Button
                        size="small"
                        variant="plain"
                        className="text-danger"
                        onClick={() => window.confirm(`Cancelar a inscrição de ${r.buyer_name}?`) && act(api(`/events/${slug}/registrations/${r.code}/cancel`, { method: "POST", body: { ticket_ids: [] } }), "Inscrição cancelada.")}
                      >
                        Cancelar
                      </Button>
                    )}
                  </div>
                )}
              </div>
              <ul className="mt-2 flex flex-wrap gap-1.5">
                {r.tickets.map((t) => (
                  <li key={t.id} className={cn("rounded-full px-3 py-1 footnote", t.status === "used" ? "bg-success/15 text-success" : t.status === "cancelled" ? "bg-fill line-through text-text-secondary" : "bg-fill")}>
                    {t.attendee_name} · {AGE_LABEL[t.age_group] ?? t.age_group}
                    {t.priority && " · prioridade"} · {TICKET_STATUS[t.status] ?? t.status}
                  </li>
                ))}
              </ul>
            </li>
          ))}
          {shown.length === 0 && <li className="py-8 text-center text-text-secondary">{rows.length ? "Nada encontrado." : "Nenhuma inscrição ainda."}</li>}
        </ul>
      )}
    </section>
  );
}

function Waitlist({ slug, canNotify }: { slug: string; canNotify: boolean }) {
  const [rows, setRows] = useState<WaitlistRow[] | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const load = useCallback(
    () =>
      api<WaitlistRow[]>(`/events/${slug}/waitlist`)
        .then(setRows)
        .catch(() => setRows([])),
    [slug],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function notify() {
    const r = await api<{ notified: number; free_seats: number }>(`/events/${slug}/waitlist/notify`, { method: "POST" }).catch(() => null);
    setMessage(r ? (r.notified ? `${r.notified} chamado(s) por e-mail.` : "Nenhuma vaga livre para chamar a fila agora.") : "Não foi possível chamar a fila.");
    load();
  }

  return (
    <section>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-text-secondary">Quem cancela libera a vaga, e o próximo da fila recebe um e-mail com 24 horas para se inscrever.</p>
        {canNotify && (
          <Button size="small" variant="secondary" onClick={notify}>
            Chamar a fila agora
          </Button>
        )}
      </div>
      {message && <Notice tone="info" title={message} className="mt-4" />}
      {!rows ? (
        <div className="grid place-items-center py-12 text-text-secondary">
          <Spinner />
        </div>
      ) : (
        <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
          {rows.map((w) => (
            <li key={w.id} className="flex min-h-[56px] flex-wrap items-center justify-between gap-3 px-4 py-2">
              <span className="min-w-0">
                <span className="block font-medium">
                  {w.position ? `${w.position}º · ` : ""}
                  {w.name} · {w.quantity} {w.quantity === 1 ? "pessoa" : "pessoas"}
                </span>
                <span className="block footnote text-text-secondary">
                  {w.email}
                  {w.phone && ` · ${w.phone}`}
                </span>
              </span>
              <span className="footnote text-text-secondary">
                {WAITLIST_STATUS[w.status]}
                {w.status === "notified" && w.hold_until && ` até ${new Date(w.hold_until).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}`}
              </span>
            </li>
          ))}
          {rows.length === 0 && <li className="px-4 py-8 text-center text-text-secondary">Ninguém na lista de espera.</li>}
        </ul>
      )}
    </section>
  );
}

function Reception({ slug, canChange }: { slug: string; canChange: boolean }) {
  const [info, setInfo] = useState<{ code: string | null; path: string } | null>(null);
  useEffect(() => {
    api<{ code: string | null; path: string }>(`/events/${slug}/reception`)
      .then(setInfo)
      .catch(() => setInfo(null));
  }, [slug]);
  if (!info) return null;
  const link = typeof window === "undefined" ? info.path : `${window.location.origin}${info.path}`;
  return (
    <section className="max-w-xl space-y-4 rounded-card bg-surface p-5 shadow-card">
      <h2 className="title-3">Recepção na porta</h2>
      <p className="text-text-secondary">
        Os voluntários abrem o link no celular, digitam o nome e o código. Eles só fazem check-in deste evento e não veem e-mails nem telefones. Quem é da equipe e já entrou no sistema não precisa do código.
      </p>
      <div>
        <p className="footnote text-text-secondary">Link da recepção</p>
        <a href={info.path} target="_blank" rel="noreferrer" className="break-all text-accent-text">
          {link}
        </a>
      </div>
      <div>
        <p className="footnote text-text-secondary">Código da recepção</p>
        <p className="title-1 font-mono tracking-[0.3em]">{info.code ?? "—"}</p>
      </div>
      {canChange && (
        <Button
          variant="secondary"
          onClick={async () => {
            if (!window.confirm("Gerar um código novo? Quem entrou com o código atual vai precisar entrar de novo.")) return;
            setInfo(await api<{ code: string; path: string }>(`/events/${slug}/reception/code`, { method: "POST" }));
          }}
        >
          Gerar código novo
        </Button>
      )}
    </section>
  );
}
