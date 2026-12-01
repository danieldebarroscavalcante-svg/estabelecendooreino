"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError, can, canChurch } from "@/lib/api";
import { ALERT_OUTCOMES, slaLabel, TASK_OUTCOMES, whatsapp, type Alert, type Board, type Task, type Track } from "@/lib/care";
import { formatPhone, type PersonSummary } from "@/lib/people";
import { useSession } from "@/lib/session";

type Tab = "minhas" | "jornada" | "tarefas" | "afastados" | "configurar";

/** Care: first contact with visitors, the journey board and absence alerts (F1-13, F1-14, F1-23). */
export default function CuidadoPage() {
  const { me } = useSession();
  const [tab, setTab] = useState<Tab>("minhas");
  const tabs: { value: Tab; label: string }[] = [
    { value: "minhas", label: "Minhas tarefas" },
    ...(can(me, "journey.read") ? [{ value: "jornada" as Tab, label: "Jornada" }, { value: "tarefas" as Tab, label: "Primeiro contato" }] : []),
    ...(can(me, "absence_alerts.read") ? [{ value: "afastados" as Tab, label: "Afastados" }] : []),
    ...(canChurch(me, "journey.write") ? [{ value: "configurar" as Tab, label: "Configurar" }] : []),
  ];
  return (
    <>
      <h1 className="title-large">Cuidado</h1>
      <p className="text-text-secondary mt-1">Ninguém fica sem contato: boas-vindas a quem visitou, a jornada de cada pessoa e quem anda afastado.</p>
      {tabs.length > 1 && (
        <div className="mt-6 overflow-x-auto">
          <div className="min-w-[560px] max-w-3xl">
            <Segmented<Tab> label="Seções do cuidado" value={tab} onChange={setTab} options={tabs} />
          </div>
        </div>
      )}
      <div className="mt-8">
        {tab === "minhas" && <Mine />}
        {tab === "jornada" && <JourneyBoard />}
        {tab === "tarefas" && <AllTasks />}
        {tab === "afastados" && <Alerts />}
        {tab === "configurar" && <Configure />}
      </div>
    </>
  );
}

function ContactLinks({ phone, email }: { phone: string | null; email: string | null }) {
  return (
    <p className="footnote mt-1 flex flex-wrap gap-x-3">
      {phone && (
        <>
          <a href={whatsapp(phone)!} target="_blank" rel="noreferrer" className="text-accent-text">
            WhatsApp {formatPhone(phone)}
          </a>
          <a href={`tel:+55${phone}`} className="text-accent-text">
            Ligar
          </a>
        </>
      )}
      {email && <span className="text-text-secondary">{email}</span>}
      {!phone && !email && <span className="text-text-secondary">Sem telefone nem e-mail no cadastro</span>}
    </p>
  );
}

function TaskCard({ task, onDone }: { task: Task; onDone: () => Promise<unknown> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function register(outcome: string) {
    setBusy(true);
    setError(null);
    try {
      await api(`/care/tasks/${task.id}`, { method: "POST", body: { outcome } });
      await onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível registrar.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <article className="rounded-card bg-surface p-4 shadow-card">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Link href={`/painel/pessoas/${task.person.id}`} className="headline hover:underline underline-offset-4">
          {task.person.name}
        </Link>
        <span className={`footnote ${task.overdue ? "text-danger" : "text-text-secondary"}`}>
          {task.overdue ? "Atrasado" : `Até ${new Date(task.due_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}`}
          {task.level > 0 && ` · ${task.level_label}`}
        </span>
      </div>
      <p className="footnote text-text-secondary">Primeiro contato de boas-vindas{task.attempts > 0 && ` · ${task.attempts} tentativa(s)`}</p>
      <ContactLinks phone={task.person.phone} email={task.person.email} />
      {error && <Notice tone="error" title={error} className="mt-3" />}
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {TASK_OUTCOMES.map((o) => (
          <Button key={o.value} size="small" variant={o.value === "contato_feito" ? "primary" : "secondary"} disabled={busy} onClick={() => register(o.value)}>
            {o.label}
          </Button>
        ))}
      </div>
    </article>
  );
}

function AlertCard({ alert, onDone }: { alert: Alert; onDone: () => Promise<unknown> }) {
  const [busy, setBusy] = useState(false);
  async function register(outcome: string) {
    setBusy(true);
    try {
      await api(`/care/alerts/${alert.id}`, { method: "POST", body: { outcome } });
      await onDone();
    } finally {
      setBusy(false);
    }
  }
  return (
    <article className="rounded-card bg-surface p-4 shadow-card">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Link href={`/painel/pessoas/${alert.person.id}`} className="headline hover:underline underline-offset-4">
          {alert.person.name}
        </Link>
        <span className="footnote text-warning">{alert.weeks_absent} semanas sem presença</span>
      </div>
      <p className="footnote text-text-secondary">
        {alert.cell ? `MER HOME ${alert.cell}` : "Sem MER HOME"}
        {alert.last_presence_at && ` · última presença em ${new Date(alert.last_presence_at).toLocaleDateString("pt-BR")}`}
      </p>
      <ContactLinks phone={alert.person.phone} email={alert.person.email} />
      {alert.status === "aberto" ? (
        <div className="mt-3 grid grid-cols-3 gap-2">
          {ALERT_OUTCOMES.map((o) => (
            <Button key={o.value} size="small" variant={o.value === "contato_feito" ? "primary" : "secondary"} disabled={busy} onClick={() => register(o.value)}>
              {o.label}
            </Button>
          ))}
        </div>
      ) : (
        <p className="footnote mt-2 text-success">{ALERT_OUTCOMES.find((o) => o.value === alert.outcome)?.label ?? alert.status}</p>
      )}
    </article>
  );
}

function Mine() {
  const [data, setData] = useState<{ tasks: Task[]; alerts: Alert[] } | null>(null);
  const load = useCallback(() => api<{ tasks: Task[]; alerts: Alert[] }>("/care/my").then(setData), []);
  useEffect(() => {
    load().catch(() => setData({ tasks: [], alerts: [] }));
  }, [load]);
  if (!data) return <Spinner size={24} />;
  if (!data.tasks.length && !data.alerts.length) {
    return (
      <div className="rounded-card bg-surface p-8 text-center shadow-card">
        <Icon name="check" size={36} className="mx-auto text-success" />
        <p className="headline mt-3">Nada pendente com você</p>
        <p className="footnote text-text-secondary mt-1">Quando alguém precisar de um contato seu, aparece aqui e chega por e-mail.</p>
      </div>
    );
  }
  return (
    <div className="space-y-6">
      {data.tasks.length > 0 && (
        <section className="space-y-3">
          <h2 className="title-3">Boas-vindas a visitantes</h2>
          {data.tasks.map((t) => (
            <TaskCard key={t.id} task={t} onDone={load} />
          ))}
        </section>
      )}
      {data.alerts.length > 0 && (
        <section className="space-y-3">
          <h2 className="title-3">Pessoas afastadas</h2>
          {data.alerts.map((a) => (
            <AlertCard key={a.id} alert={a} onDone={load} />
          ))}
        </section>
      )}
    </div>
  );
}

function JourneyBoard() {
  const [tracks, setTracks] = useState<Track[]>([]);
  const [trackId, setTrackId] = useState("");
  const [board, setBoard] = useState<Board | null>(null);
  useEffect(() => {
    api<Track[]>("/care/tracks").then(setTracks);
  }, []);
  useEffect(() => {
    api<Board>(`/care/journey${trackId ? `?track_id=${trackId}` : ""}`).then(setBoard);
  }, [trackId]);
  if (!board) return <Spinner size={24} />;
  if (!board.track) return <p className="text-text-secondary">Nenhuma trilha configurada.</p>;
  return (
    <div className="space-y-4">
      {tracks.length > 1 && (
        <SelectField label="Trilha" surface="canvas" value={trackId || board.track.id} onChange={(e) => setTrackId(e.target.value)} className="max-w-xs">
          {tracks.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </SelectField>
      )}
      <div className="flex gap-3 overflow-x-auto pb-2">
        {board.columns.map((col, i) => (
          <section key={col.step.id} className="w-60 shrink-0 rounded-card bg-surface p-3 shadow-card">
            <p className="caption uppercase tracking-wider text-accent-text font-semibold">Etapa {i + 1}</p>
            <h3 className="headline">{col.step.name}</h3>
            <p className="footnote text-text-secondary">
              {col.step.completion_label} · {slaLabel(col.step.sla_hours)}
            </p>
            <ul className="mt-3 space-y-1.5">
              {col.people.map((p) => (
                <li key={p.enrollment_id}>
                  <Link href={`/painel/pessoas/${p.person.id}`} className={`block rounded-[10px] px-2 py-1.5 footnote hover:bg-fill ${p.late ? "text-warning" : ""}`}>
                    {p.person.name}
                    {p.late && " · atrasado"}
                  </Link>
                </li>
              ))}
              {col.people.length === 0 && <li className="footnote text-text-secondary px-2">Ninguém nesta etapa</li>}
            </ul>
          </section>
        ))}
      </div>
      <p className="footnote text-text-secondary">Cada pessoa aparece na próxima etapa que falta. Abra a ficha para marcar etapas manuais.</p>
    </div>
  );
}

function AllTasks() {
  const [status, setStatus] = useState<"abertas" | "concluidas">("abertas");
  const [items, setItems] = useState<Task[] | null>(null);
  const load = useCallback(() => api<Task[]>(`/care/tasks?status=${status}`).then(setItems), [status]);
  useEffect(() => {
    load();
  }, [load]);
  return (
    <div className="space-y-4">
      <div className="max-w-xs">
        <Segmented
          label="Situação"
          value={status}
          onChange={setStatus}
          options={[
            { value: "abertas", label: "Abertas" },
            { value: "concluidas", label: "Concluídas" },
          ]}
        />
      </div>
      {!items ? (
        <Spinner size={24} />
      ) : (
        <div className="overflow-x-auto rounded-card bg-surface shadow-card">
          <table className="w-full text-left">
            <thead className="footnote text-text-secondary">
              <tr>
                <th className="px-4 py-3 font-medium">Pessoa</th>
                <th className="px-4 py-3 font-medium">Com quem está</th>
                <th className="px-4 py-3 font-medium">{status === "abertas" ? "Prazo" : "Resultado"}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((t) => (
                <tr key={t.id} className="border-t border-separator/70">
                  <td className="px-4 py-3">
                    <Link href={`/painel/pessoas/${t.person.id}`} className="hover:underline underline-offset-4">
                      {t.person.name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-text-secondary">
                    {t.assignee ?? "ninguém disponível"} <span className="footnote">({t.level_label})</span>
                  </td>
                  <td className={`px-4 py-3 ${t.overdue ? "text-danger" : "text-text-secondary"}`}>
                    {status === "abertas" ? (t.overdue ? "Atrasado" : new Date(t.due_at).toLocaleDateString("pt-BR")) : t.outcome_label}
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={3} className="px-4 py-8 text-center text-text-secondary">
                    {status === "abertas" ? "Nenhum primeiro contato pendente." : "Nenhum ainda."}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      <p className="footnote text-text-secondary">
        Prazo de 48 h. Sem contato, a tarefa passa ao líder do MER HOME em 72 h e a um pastor em 5 dias, com e-mail a cada nível.
      </p>
    </div>
  );
}

function Alerts() {
  const [status, setStatus] = useState<"aberto" | "fechado">("aberto");
  const [items, setItems] = useState<Alert[] | null>(null);
  const load = useCallback(() => api<Alert[]>(`/care/alerts?status=${status}`).then(setItems), [status]);
  useEffect(() => {
    load();
  }, [load]);
  return (
    <div className="space-y-4">
      <div className="max-w-xs">
        <Segmented
          label="Situação"
          value={status}
          onChange={setStatus}
          options={[
            { value: "aberto", label: "Abertos" },
            { value: "fechado", label: "Fechados" },
          ]}
        />
      </div>
      {!items ? (
        <Spinner size={24} />
      ) : items.length === 0 ? (
        <p className="rounded-card bg-surface p-8 text-center text-text-secondary shadow-card">{status === "aberto" ? "Ninguém afastado agora." : "Nenhum alerta fechado ainda."}</p>
      ) : (
        <div className="space-y-3">
          {items.map((a) => (
            <AlertCard key={a.id} alert={a} onDone={load} />
          ))}
        </div>
      )}
    </div>
  );
}

function Configure() {
  const [settings, setSettings] = useState<{ absence_weeks: number; consolidators: { id: string; name: string }[] } | null>(null);
  const [tracks, setTracks] = useState<Track[] | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PersonSummary[]>([]);
  const [weeks, setWeeks] = useState("3");
  const [newStep, setNewStep] = useState("");
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const load = useCallback(
    () =>
      Promise.all([api<{ absence_weeks: number; consolidators: { id: string; name: string }[] }>("/care/settings"), api<Track[]>("/care/tracks")]).then(([s, t]) => {
        setSettings(s);
        setWeeks(String(s.absence_weeks));
        setTracks(t);
      }),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (query.trim().length < 2) return;
    const timer = setTimeout(() => api<{ items: PersonSummary[] }>(`/people?q=${encodeURIComponent(query)}&limit=8`).then((r) => setResults(r.items)), 250);
    return () => clearTimeout(timer);
  }, [query]);

  async function save(body: Record<string, unknown>) {
    setMessage(null);
    try {
      setSettings(await api("/care/settings", { method: "PUT", body }));
      setMessage({ tone: "success", text: "Salvo." });
    } catch (e) {
      setMessage({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível salvar." });
    }
  }

  async function step(path: string, method: string, body: unknown) {
    setMessage(null);
    try {
      await api(path, { method, body });
      await load();
    } catch (e) {
      setMessage({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível salvar." });
    }
  }

  if (!settings || !tracks) return <Spinner size={24} />;
  const ids = settings.consolidators.map((c) => c.id);
  const main = tracks.find((t) => t.is_default) ?? tracks[0];
  return (
    <div className="max-w-2xl space-y-6">
      {message && <Notice tone={message.tone} title={message.text} />}
      <section className="rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Equipe de consolidação</h2>
        <p className="footnote text-text-secondary mt-1">Quem faz o primeiro contato com os visitantes, em revezamento. Sem equipe, a tarefa vai direto ao líder do MER HOME do visitante ou a um pastor.</p>
        <ul className="mt-3 space-y-1">
          {settings.consolidators.map((c) => (
            <li key={c.id} className="flex items-center justify-between">
              <span>{c.name}</span>
              <Button size="small" variant="plain" className="text-danger" onClick={() => save({ consolidators: ids.filter((x) => x !== c.id) })}>
                Tirar
              </Button>
            </li>
          ))}
          {settings.consolidators.length === 0 && <li className="footnote text-text-secondary">Ninguém ainda.</li>}
        </ul>
        <div className="mt-3">
          <SearchField value={query} onChange={setQuery} placeholder="Adicionar pessoa" label="Buscar pessoa" />
          <ul className="mt-2">
            {(query.trim().length < 2 ? [] : results)
              .filter((p) => !ids.includes(p.id))
              .map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    className="w-full rounded-[10px] px-2 py-2 text-left hover:bg-fill"
                    onClick={() => {
                      setQuery("");
                      save({ consolidators: [...ids, p.id] });
                    }}
                  >
                    {p.name}
                  </button>
                </li>
              ))}
          </ul>
        </div>
      </section>

      <section className="rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Alerta de afastado</h2>
        <div className="mt-3 flex items-end gap-3">
          <TextField label="Semanas sem presença" type="number" inputMode="numeric" min={1} max={12} value={weeks} onChange={(e) => setWeeks(e.target.value)} className="w-48" />
          <Button variant="secondary" onClick={() => save({ absence_weeks: Number(weeks) })}>
            Salvar
          </Button>
        </div>
        <p className="footnote text-text-secondary mt-2">Conta presença em culto e em MER HOME. O alerta vai ao líder do MER HOME da pessoa, ou aos pastores se ela não tiver grupo.</p>
      </section>

      {main && (
        <section className="rounded-card bg-surface p-5 shadow-card">
          <h2 className="title-3">Trilha {main.name}</h2>
          <p className="footnote text-text-secondary mt-1">Visitantes novos entram nesta trilha sozinhos.</p>
          <ol className="mt-3 divide-y divide-separator/70">
            {main.steps.map((s) => (
              <li key={s.id} className="flex items-center justify-between gap-3 py-2">
                <div className="min-w-0">
                  <p className={s.is_active ? undefined : "text-text-secondary line-through"}>
                    {s.position}. {s.name}
                  </p>
                  <p className="footnote text-text-secondary">
                    {s.completion_label} · {slaLabel(s.sla_hours)}
                  </p>
                </div>
                <Toggle label={`${s.name}: ativa`} checked={s.is_active} onChange={(v) => step(`/care/steps/${s.id}`, "PATCH", { is_active: v })} />
              </li>
            ))}
          </ol>
          <div className="mt-3 flex items-end gap-3">
            <TextField label="Nova etapa (marcada à mão)" value={newStep} onChange={(e) => setNewStep(e.target.value)} className="flex-1" />
            <Button
              variant="secondary"
              disabled={newStep.trim().length < 2}
              onClick={() => {
                step(`/care/tracks/${main.id}/steps`, "POST", { name: newStep });
                setNewStep("");
              }}
            >
              Adicionar
            </Button>
          </div>
        </section>
      )}
    </div>
  );
}
