"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError, can } from "@/lib/api";
import { STATUS_LABELS, type CellMeta, type CellSummary, type JoinRequest } from "@/lib/cells";
import { formatPhone } from "@/lib/people";
import { WEEKDAYS } from "@/lib/services";
import { useSession } from "@/lib/session";

type Tab = "grupos" | "relatorios" | "pedidos" | "estrutura";

export default function MerHomePanel() {
  const { me } = useSession();
  const [meta, setMeta] = useState<CellMeta | null>(null);
  const [items, setItems] = useState<CellSummary[] | null>(null);
  const [tab, setTab] = useState<Tab>("grupos");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      Promise.all([api<CellMeta>("/cells/meta"), api<CellSummary[]>("/cells")])
        .then(([m, list]) => {
          setMeta(m);
          setItems(list);
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  const label = meta?.label ?? "MER HOME";
  const pending = items?.reduce((sum, c) => sum + (c.pending_requests ?? 0), 0) ?? 0;
  const showHierarchy = (meta?.supervisions.length ?? 0) > 0;
  const tabs: { value: Tab; label: string }[] = [
    { value: "grupos", label: "Grupos" },
    ...(can(me, "cell_reports.read") ? [{ value: "relatorios" as Tab, label: "Relatórios" }] : []),
    { value: "pedidos", label: pending ? `Pedidos (${pending})` : "Pedidos" },
    ...(meta?.can_manage ? [{ value: "estrutura" as Tab, label: "Estrutura" }] : []),
  ];

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="title-large">{label}</h1>
          <p className="text-text-secondary mt-1">{items ? `${items.length} ${items.length === 1 ? "grupo" : "grupos"}` : "Pequenos grupos nas casas"}</p>
        </div>
        {meta?.can_manage && <Button onClick={() => setCreating(true)}>Novo grupo</Button>}
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!items || !meta ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <div className="mt-6 max-w-md">
            <Segmented<Tab> label={`Seções do ${label}`} value={tab} onChange={setTab} options={tabs} />
          </div>
          <div className="mt-6">
            {tab === "grupos" && (
              <div className="overflow-x-auto rounded-card bg-surface shadow-card">
                <table className="w-full text-left">
                  <thead className="footnote text-text-secondary">
                    <tr>
                      <th className="px-4 py-3 font-medium">Grupo</th>
                      <th className="px-4 py-3 font-medium">Encontro</th>
                      <th className="px-4 py-3 font-medium hidden md:table-cell">Liderança</th>
                      {showHierarchy && <th className="px-4 py-3 font-medium hidden lg:table-cell">Supervisão</th>}
                      <th className="px-4 py-3 font-medium text-right">Pessoas</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((c) => (
                      <tr key={c.id} className="border-t border-separator/70">
                        <td className="px-4 py-3">
                          <Link href={`/painel/mer-home/${c.id}`} className="font-medium hover:underline underline-offset-4">
                            {c.name}
                          </Link>
                          <span className="block footnote text-text-secondary">
                            {STATUS_LABELS[c.status]}
                            {!c.has_location && " · sem ponto no mapa"}
                            {(c.pending_requests ?? 0) > 0 && ` · ${c.pending_requests} pedido(s)`}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-text-secondary">{c.meeting}</td>
                        <td className="px-4 py-3 text-text-secondary hidden md:table-cell">{c.leaders.join(", ") || "—"}</td>
                        {showHierarchy && <td className="px-4 py-3 text-text-secondary hidden lg:table-cell">{c.supervision?.name ?? "—"}</td>}
                        <td className="px-4 py-3 text-right tabular-nums">{c.members ?? 0}</td>
                      </tr>
                    ))}
                    {items.length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-4 py-10 text-center text-text-secondary">
                          {meta.can_manage ? "Nenhum grupo ainda. Comece em Novo grupo." : "Você ainda não lidera nenhum grupo."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
            {tab === "relatorios" && <Overview />}
            {tab === "pedidos" && <Requests cells={items} onChange={load} />}
            {tab === "estrutura" && <Structure meta={meta} onChange={load} />}
          </div>
        </>
      )}
      {meta && <NewCellSheet open={creating} meta={meta} onClose={() => setCreating(false)} onDone={load} />}
    </>
  );
}

function Requests({ cells, onChange }: { cells: CellSummary[]; onChange: () => Promise<unknown> }) {
  const [items, setItems] = useState<JoinRequest[] | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; title: string; text?: string } | null>(null);
  const [forwarding, setForwarding] = useState<JoinRequest | null>(null);

  const load = useCallback(() => api<JoinRequest[]>("/cells/requests").then(setItems), []);
  useEffect(() => {
    load().catch(() => setItems([]));
  }, [load]);

  async function act(path: string, body?: unknown) {
    setNotice(null);
    try {
      const result = await api<{ address?: string; meeting?: string }>(path, { method: "POST", body: body ?? {} });
      if (result.address) setNotice({ tone: "success", title: "Pedido aceito", text: `Combine com a pessoa pelo WhatsApp. Endereço: ${result.address} · ${result.meeting}. Se ela informou e-mail, o endereço já foi enviado.` });
      await Promise.all([load(), onChange()]);
    } catch (e) {
      setNotice({ tone: "error", title: e instanceof ApiError ? e.message : "Não foi possível concluir." });
    }
  }

  if (!items) return <Spinner size={24} />;
  return (
    <div className="space-y-4">
      {notice && (
        <Notice tone={notice.tone} title={notice.title}>
          {notice.text}
        </Notice>
      )}
      {items.length === 0 && <p className="rounded-card bg-surface p-8 text-center text-text-secondary shadow-card">Nenhum pedido esperando resposta.</p>}
      {items.map((r) => (
        <article key={r.id} className="rounded-card bg-surface p-4 shadow-card">
          <p className="headline">{r.name}</p>
          <p className="footnote text-text-secondary">
            Quer participar do {r.cell.name} · {new Date(r.created_at).toLocaleDateString("pt-BR")}
          </p>
          <p className="footnote mt-2">
            {r.phone && (
              <a href={`https://wa.me/55${r.phone}`} target="_blank" rel="noreferrer" className="text-accent-text">
                WhatsApp {formatPhone(r.phone)}
              </a>
            )}
            {r.email && <span className="text-text-secondary"> · {r.email}</span>}
          </p>
          {r.message && <p className="mt-2 rounded-control bg-fill/60 px-3 py-2 footnote">&ldquo;{r.message}&rdquo;</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="small" onClick={() => act(`/cells/requests/${r.id}/accept`)}>
              Aceitar
            </Button>
            {cells.length > 1 && (
              <Button size="small" variant="secondary" onClick={() => setForwarding(r)}>
                Indicar outro grupo
              </Button>
            )}
            <Button size="small" variant="plain" className="text-danger" onClick={() => window.confirm("Recusar o pedido?") && act(`/cells/requests/${r.id}/decline`)}>
              Recusar
            </Button>
          </div>
        </article>
      ))}
      <ForwardSheet request={forwarding} onClose={() => setForwarding(null)} onPick={async (cellId) => {
          if (forwarding) await act(`/cells/requests/${forwarding.id}/forward`, { cell_id: cellId });
        }} />
    </div>
  );
}

function ForwardSheet({ request, onClose, onPick }: { request: JoinRequest | null; onClose: () => void; onPick: (cellId: string) => Promise<void> | void }) {
  const [options, setOptions] = useState<{ id: string; name: string; meeting: string; district: string | null }[]>([]);
  useEffect(() => {
    if (request) api<{ items: { id: string; name: string; meeting: string; district: string | null }[] }>("/public/cells").then((r) => setOptions(r.items));
  }, [request]);
  return (
    <Sheet open={!!request} onClose={onClose} title="Indicar outro grupo">
      <ul className="divide-y divide-separator/70">
        {options
          .filter((c) => c.id !== request?.cell.id)
          .map((c) => (
            <li key={c.id}>
              <button
                type="button"
                className="w-full min-h-[52px] rounded-[10px] px-1 py-2 text-left hover:bg-fill"
                onClick={async () => {
                  await onPick(c.id);
                  onClose();
                }}
              >
                <span className="block">{c.name}</span>
                <span className="block footnote text-text-secondary">
                  {c.meeting}
                  {c.district && ` · ${c.district}`}
                </span>
              </button>
            </li>
          ))}
      </ul>
    </Sheet>
  );
}

function Structure({ meta, onChange }: { meta: CellMeta; onChange: () => Promise<unknown> }) {
  const [network, setNetwork] = useState("");
  const [supervision, setSupervision] = useState("");
  const [supervisionNetwork, setSupervisionNetwork] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function create(path: string, body: unknown, reset: () => void) {
    setError(null);
    try {
      await api(path, { method: "POST", body });
      reset();
      await onChange();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
    }
  }

  return (
    <div className="max-w-xl space-y-6">
      <p className="text-text-secondary">
        Supervisões e redes são opcionais. Enquanto a igreja não usar, as telas mostram só os grupos. Quem supervisiona recebe o papel Supervisor em Papéis e acesso.
      </p>
      {error && <Notice tone="error" title={error} />}
      <section className="rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Supervisões</h2>
        <ul className="mt-2 footnote text-text-secondary">
          {meta.supervisions.map((s) => (
            <li key={s.id}>
              {s.name}
              {s.network_id && ` · ${meta.networks.find((n) => n.id === s.network_id)?.name ?? ""}`}
            </li>
          ))}
          {meta.supervisions.length === 0 && <li>Nenhuma ainda.</li>}
        </ul>
        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_180px_auto] sm:items-end">
          <TextField label="Nova supervisão" value={supervision} onChange={(e) => setSupervision(e.target.value)} />
          {meta.networks.length > 0 && (
            <SelectField label="Rede" value={supervisionNetwork} onChange={(e) => setSupervisionNetwork(e.target.value)}>
              <option value="">Sem rede</option>
              {meta.networks.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.name}
                </option>
              ))}
            </SelectField>
          )}
          <Button variant="secondary" disabled={supervision.trim().length < 2} onClick={() => create("/cells/supervisions", { name: supervision, network_id: supervisionNetwork || null }, () => setSupervision(""))}>
            Criar
          </Button>
        </div>
      </section>
      <section className="rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Redes</h2>
        <ul className="mt-2 footnote text-text-secondary">
          {meta.networks.map((n) => (
            <li key={n.id}>{n.name}</li>
          ))}
          {meta.networks.length === 0 && <li>Nenhuma ainda. Use só se houver várias supervisões.</li>}
        </ul>
        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
          <TextField label="Nova rede" value={network} onChange={(e) => setNetwork(e.target.value)} />
          <Button variant="secondary" disabled={network.trim().length < 2} onClick={() => create("/cells/networks", { name: network }, () => setNetwork(""))}>
            Criar
          </Button>
        </div>
      </section>
    </div>
  );
}

function NewCellSheet({ open, meta, onClose, onDone }: { open: boolean; meta: CellMeta; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [weekday, setWeekday] = useState("3");
  const [time, setTime] = useState("20:00");
  const [supervision, setSupervision] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await api("/cells", { method: "POST", body: { name, meeting_weekday: Number(weekday), meeting_time: time, supervision_id: supervision || null } });
      await onDone();
      setName("");
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title={`Novo ${meta.label}`}>
      <div className="space-y-5">
        <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex.: Família Souza" />
        <div className="grid grid-cols-2 gap-3">
          <SelectField label="Dia" value={weekday} onChange={(e) => setWeekday(e.target.value)}>
            {WEEKDAYS.map((d, i) => (
              <option key={d} value={i}>
                {d}
              </option>
            ))}
          </SelectField>
          <TextField label="Horário" type="time" value={time} onChange={(e) => setTime(e.target.value)} />
        </div>
        {meta.supervisions.length > 0 && (
          <SelectField label="Supervisão" value={supervision} onChange={(e) => setSupervision(e.target.value)}>
            <option value="">Sem supervisão</option>
            {meta.supervisions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </SelectField>
        )}
        <p className="footnote text-text-secondary">Endereço, ponto no mapa, líder e participantes se definem na página do grupo.</p>
        {error && <Notice tone="error" title={error} />}
        <Button block loading={busy} disabled={name.trim().length < 2} onClick={submit}>
          Criar
        </Button>
      </div>
    </Sheet>
  );
}

type OverviewRow = { id: string; name: string; meeting: string; leaders: string[]; last_report: string | null; last_present: number | null; last_visitors: number | null; missing_last_week: boolean };

/** Which groups sent the report of their last meeting (supervisors, secretariat, pastors). */
function Overview() {
  const [rows, setRows] = useState<OverviewRow[] | null>(null);
  useEffect(() => {
    api<OverviewRow[]>("/cells/reports/overview")
      .then(setRows)
      .catch(() => setRows([]));
  }, []);
  if (!rows) return <Spinner size={24} />;
  const missing = rows.filter((r) => r.missing_last_week).length;
  return (
    <div className="space-y-3">
      <p className="text-text-secondary">{missing ? `${missing} ${missing === 1 ? "grupo ainda não enviou" : "grupos ainda não enviaram"} o relatório do último encontro.` : "Todos os grupos enviaram o relatório do último encontro."}</p>
      <div className="overflow-x-auto rounded-card bg-surface shadow-card">
        <table className="w-full text-left">
          <thead className="footnote text-text-secondary">
            <tr>
              <th className="px-4 py-3 font-medium">Grupo</th>
              <th className="px-4 py-3 font-medium">Último relatório</th>
              <th className="px-4 py-3 font-medium text-right">Presentes</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t border-separator/70">
                <td className="px-4 py-3">
                  <Link href={`/painel/mer-home/${r.id}`} className="font-medium hover:underline underline-offset-4">
                    {r.name}
                  </Link>
                  <span className="block footnote text-text-secondary">{r.leaders.join(", ") || "sem liderança"}</span>
                </td>
                <td className={`px-4 py-3 ${r.missing_last_week ? "text-warning" : "text-text-secondary"}`}>
                  {r.last_report ? new Date(r.last_report + "T12:00:00").toLocaleDateString("pt-BR") : "nunca enviou"}
                  {r.missing_last_week && <span className="block footnote">falta o último encontro</span>}
                </td>
                <td className="px-4 py-3 text-right tabular-nums">
                  {r.last_present ?? "—"}
                  {r.last_visitors ? <span className="block footnote text-text-secondary">+{r.last_visitors} visitante(s)</span> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
