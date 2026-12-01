"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { CellMap } from "@/components/cells/cell-map";
import { Button, buttonClass } from "@/components/ui/button";
import { CheckField, SelectField, TextArea, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError, can } from "@/lib/api";
import { STATUS_LABELS, type CellDetail, type CellMeta } from "@/lib/cells";
import { digits, formatCep, formatPhone } from "@/lib/people";
import { WEEKDAYS } from "@/lib/services";
import { useSession } from "@/lib/session";

type Tab = "dados" | "pessoas" | "relatorios";

export default function CellPage() {
  const { id } = useParams<{ id: string }>();
  const { me } = useSession();
  const [cell, setCell] = useState<CellDetail | null>(null);
  const [meta, setMeta] = useState<CellMeta | null>(null);
  const [tab, setTab] = useState<Tab>("pessoas");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      Promise.all([api<CellDetail>(`/cells/${id}`), api<CellMeta>("/cells/meta")])
        .then(([c, m]) => {
          setCell(c);
          setMeta(m);
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [id],
  );
  useEffect(() => {
    load();
  }, [load]);

  return (
    <>
      <Link href="/painel/mer-home" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        {meta?.label ?? "MER HOME"}
      </Link>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!cell || !meta ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <h1 className="title-large mt-2">{cell.name}</h1>
          <p className="text-text-secondary mt-1">
            {cell.meeting} · {STATUS_LABELS[cell.status]}
            {cell.leaders.length > 0 && ` · liderança: ${cell.leaders.join(", ")}`}
          </p>
          {can(me, "cell_reports.write") && (
            <Link href={`/painel/mer-home/${cell.id}/relatorio`} className={buttonClass("primary", "large") + " mt-5"}>
              Enviar relatório do encontro
            </Link>
          )}
          <div className="mt-6 max-w-md">
            <Segmented<Tab>
              label="Seções do grupo"
              value={tab}
              onChange={setTab}
              options={[
                { value: "pessoas", label: "Pessoas" },
                { value: "relatorios", label: "Relatórios" },
                { value: "dados", label: "Dados e mapa" },
              ]}
            />
          </div>
          <div className="mt-8">
            {tab === "pessoas" && <People cell={cell} onChange={load} />}
            {tab === "relatorios" && <History cellId={cell.id} />}
            {tab === "dados" && <CellForm key={cell.id} cell={cell} meta={meta} onSaved={setCell} />}
          </div>
        </>
      )}
    </>
  );
}

function People({ cell, onChange }: { cell: CellDetail; onChange: () => Promise<unknown> }) {
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function act(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await onChange();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  const members = cell.members ?? [];
  return (
    <div className="space-y-4">
      {error && <Notice tone="error" title={error} />}
      <div className="overflow-x-auto rounded-card bg-surface shadow-card">
        <table className="w-full text-left">
          <tbody>
            {members.map((m) => {
              const leader = cell.leader_ids.includes(m.id);
              return (
                <tr key={m.id} className="border-t border-separator/70 first:border-t-0">
                  <td className="px-4 py-3">
                    <Link href={`/painel/pessoas/${m.id}`} className="font-medium hover:underline underline-offset-4">
                      {m.name}
                    </Link>
                    <span className="block footnote text-text-secondary">
                      {leader ? "Líder" : m.role_label} · desde {new Date(m.joined_on + "T12:00:00").toLocaleDateString("pt-BR")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-text-secondary hidden sm:table-cell">
                    {m.phone && (
                      <a href={`https://wa.me/55${m.phone}`} target="_blank" rel="noreferrer" className="text-accent-text">
                        {formatPhone(m.phone)}
                      </a>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    {cell.can_manage && !leader && (
                      <Button size="small" variant="plain" onClick={() => act(api(`/cells/${cell.id}/leaders`, { method: "POST", body: { person_id: m.id } }))}>
                        Tornar líder
                      </Button>
                    )}
                    {cell.can_manage && leader && (
                      <Button size="small" variant="plain" onClick={() => window.confirm(`Tirar ${m.name} da liderança?`) && act(api(`/cells/${cell.id}/leaders/${m.id}`, { method: "DELETE" }))}>
                        Tirar da liderança
                      </Button>
                    )}
                    {cell.can_edit && !leader && (
                      <Button size="small" variant="plain" className="text-danger" onClick={() => window.confirm(`Tirar ${m.name} do grupo?`) && act(api(`/cells/${cell.id}/members/${m.id}`, { method: "DELETE" }))}>
                        Tirar
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
            {members.length === 0 && (
              <tr>
                <td className="px-4 py-8 text-center text-text-secondary">Ninguém no grupo ainda.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {cell.can_manage && <p className="footnote text-text-secondary px-1">Para liderar, a pessoa precisa ter entrado no app ao menos uma vez. A liderança usa a verificação em duas etapas.</p>}
      {cell.can_edit && (
        <Button variant="secondary" onClick={() => setAdding(true)}>
          <Icon name="plus" size={18} />
          Adicionar pessoa
        </Button>
      )}
      <AddPersonSheet cellId={cell.id} open={adding} onClose={() => setAdding(false)} onDone={onChange} />
    </div>
  );
}

function AddPersonSheet({ cellId, open, onClose, onDone }: { cellId: string; open: boolean; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<{ id: string; name: string; member: boolean }[]>([]);
  const [role, setRole] = useState("participante");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || query.trim().length < 2) return;
    const timer = setTimeout(() => {
      api<{ id: string; name: string; member: boolean }[]>(`/cells/${cellId}/candidates?q=${encodeURIComponent(query)}`)
        .then(setResults)
        .catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, open, cellId]);

  async function add(personId: string) {
    setError(null);
    try {
      await api(`/cells/${cellId}/members`, { method: "POST", body: { person_id: personId, role } });
      await onDone();
      setQuery("");
      setResults([]);
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível adicionar.");
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Adicionar pessoa">
      <div className="space-y-4">
        <SearchField value={query} onChange={setQuery} placeholder="Nome de quem já tem cadastro" label="Buscar pessoa" />
        <SelectField label="Função no grupo" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="participante">Participante</option>
          <option value="anfitriao">Anfitrião</option>
          <option value="auxiliar">Auxiliar</option>
        </SelectField>
        {error && <Notice tone="error" title={error} />}
        <ul className="divide-y divide-separator/70">
          {(query.trim().length < 2 ? [] : results).map((p) => (
            <li key={p.id} className="flex min-h-[52px] items-center justify-between gap-3 py-2">
              <span>{p.name}</span>
              {p.member ? (
                <span className="footnote text-text-secondary">Já participa</span>
              ) : (
                <Button size="small" onClick={() => add(p.id)}>
                  Adicionar
                </Button>
              )}
            </li>
          ))}
        </ul>
        <p className="footnote text-text-secondary">Visitantes novos entram pelo relatório do encontro ou pelo pedido no mapa.</p>
      </div>
    </Sheet>
  );
}

function CellForm({ cell, meta, onSaved }: { cell: CellDetail; meta: CellMeta; onSaved: (cell: CellDetail) => void }) {
  const [name, setName] = useState(cell.name);
  const [weekday, setWeekday] = useState(String(cell.meeting_weekday));
  const [time, setTime] = useState(cell.meeting_time.slice(0, 5));
  const [description, setDescription] = useState(cell.description ?? "");
  const [address, setAddress] = useState({ ...cell.address, cep: formatCep(cell.address.cep) });
  const [location, setLocation] = useState(cell.location);
  const [accepts, setAccepts] = useState(cell.accepts_visitors);
  const [status, setStatus] = useState(cell.status);
  const [supervision, setSupervision] = useState(cell.supervision?.id ?? "");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  function here() {
    navigator.geolocation.getCurrentPosition(
      (p) => setLocation({ latitude: p.coords.latitude, longitude: p.coords.longitude }),
      () => setMessage({ tone: "error", text: "O navegador não liberou a localização. Toque no mapa para marcar." }),
      { enableHighAccuracy: true, timeout: 15_000 },
    );
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    const body: Record<string, unknown> = {
      name,
      meeting_weekday: Number(weekday),
      meeting_time: time,
      description: description || null,
      ...address,
      cep: digits(address.cep) || null,
      location,
      accepts_visitors: accepts,
    };
    if (cell.can_manage) {
      body.status = status;
      if (meta.supervisions.length > 0) body.supervision_id = supervision || null;
    }
    try {
      onSaved(await api<CellDetail>(`/cells/${cell.id}`, { method: "PATCH", body }));
      setMessage({ tone: "success", text: "Dados salvos." });
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof ApiError ? err.message : "Não foi possível salvar." });
    } finally {
      setBusy(false);
    }
  }

  const disabled = !cell.can_edit;
  return (
    <form onSubmit={save} className="space-y-5" noValidate>
      <fieldset disabled={disabled} className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-3">
        <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} className="sm:col-span-3" />
        <SelectField label="Dia" value={weekday} onChange={(e) => setWeekday(e.target.value)}>
          {WEEKDAYS.map((d, i) => (
            <option key={d} value={i}>
              {d}
            </option>
          ))}
        </SelectField>
        <TextField label="Horário" type="time" value={time} onChange={(e) => setTime(e.target.value)} />
        {cell.can_manage && (
          <SelectField label="Situação" value={status} onChange={(e) => setStatus(e.target.value as CellDetail["status"])}>
            {Object.entries(STATUS_LABELS).map(([value, text]) => (
              <option key={value} value={value}>
                {text}
              </option>
            ))}
          </SelectField>
        )}
        {cell.can_manage && meta.supervisions.length > 0 && (
          <SelectField label="Supervisão" value={supervision} onChange={(e) => setSupervision(e.target.value)} className="sm:col-span-3">
            <option value="">Sem supervisão</option>
            {meta.supervisions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </SelectField>
        )}
        <TextArea label="Sobre o grupo" hint="Aparece para quem participa" value={description} onChange={(e) => setDescription(e.target.value)} className="sm:col-span-3" maxLength={1000} />
      </fieldset>

      <fieldset disabled={disabled} className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-6">
        <legend className="title-3 float-left w-full col-span-full mb-1">Endereço do encontro</legend>
        <p className="footnote text-text-secondary col-span-full">Só quem participa vê o endereço. Quem pede pelo mapa recebe depois que o líder aceita.</p>
        <TextField label="CEP" inputMode="numeric" value={address.cep ?? ""} onChange={(e) => setAddress({ ...address, cep: formatCep(e.target.value) })} className="sm:col-span-2" />
        <TextField label="Rua" value={address.street ?? ""} onChange={(e) => setAddress({ ...address, street: e.target.value })} className="sm:col-span-4" />
        <TextField label="Número" value={address.number ?? ""} onChange={(e) => setAddress({ ...address, number: e.target.value })} className="sm:col-span-2" />
        <TextField label="Complemento" value={address.complement ?? ""} onChange={(e) => setAddress({ ...address, complement: e.target.value })} className="sm:col-span-4" />
        <TextField label="Bairro" value={address.district ?? ""} onChange={(e) => setAddress({ ...address, district: e.target.value })} className="sm:col-span-3" hint="Aparece no mapa público" />
        <TextField label="Cidade" value={address.city ?? ""} onChange={(e) => setAddress({ ...address, city: e.target.value })} className="sm:col-span-3" />
      </fieldset>

      <section className="space-y-3 rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Ponto no mapa</h2>
        <p className="footnote text-text-secondary">Toque no mapa sobre a casa do encontro. O mapa público mostra só um ponto aproximado, a alguns quarteirões, nunca a casa.</p>
        <CellMap picker={disabled ? undefined : { value: location, onChange: setLocation }} points={disabled && location ? [{ id: cell.id, ...location, label: cell.name }] : []} className="h-72" />
        {!disabled && (
          <div className="flex flex-wrap gap-2">
            <Button size="small" variant="secondary" onClick={here}>
              Usar minha localização
            </Button>
            {location && (
              <Button size="small" variant="plain" onClick={() => setLocation(null)}>
                Tirar o ponto
              </Button>
            )}
          </div>
        )}
        <CheckField label="Recebe visitantes pelo mapa" hint="Desmarque se o grupo está cheio" checked={accepts} onChange={(e) => setAccepts(e.target.checked)} disabled={disabled} />
      </section>

      {message && <Notice tone={message.tone} title={message.text} />}
      {!disabled && (
        <Button type="submit" size="large" loading={busy}>
          Salvar
        </Button>
      )}
    </form>
  );
}

function History({ cellId }: { cellId: string }) {
  const [items, setItems] = useState<{ id: string; held_on: string; present: number; visitors: number; notes: string | null }[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<{ id: string; held_on: string; present: number; visitors: number; notes: string | null }[]>(`/cells/${cellId}/reports`)
      .then(setItems)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [cellId]);
  if (error) return <Notice tone="error" title={error} />;
  if (!items) return <Spinner size={24} />;
  return (
    <div className="overflow-x-auto rounded-card bg-surface shadow-card">
      <table className="w-full text-left">
        <thead className="footnote text-text-secondary">
          <tr>
            <th className="px-4 py-3 font-medium">Encontro</th>
            <th className="px-4 py-3 font-medium text-right">Presentes</th>
            <th className="px-4 py-3 font-medium text-right">Visitantes</th>
          </tr>
        </thead>
        <tbody>
          {items.map((r) => (
            <tr key={r.id} className="border-t border-separator/70">
              <td className="px-4 py-3">
                {new Date(r.held_on + "T12:00:00").toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" })}
                {r.notes && <span className="block footnote text-text-secondary">{r.notes}</span>}
              </td>
              <td className="px-4 py-3 text-right tabular-nums">{r.present}</td>
              <td className="px-4 py-3 text-right tabular-nums">{r.visitors}</td>
            </tr>
          ))}
          {items.length === 0 && (
            <tr>
              <td colSpan={3} className="px-4 py-8 text-center text-text-secondary">
                Nenhum relatório enviado ainda.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
