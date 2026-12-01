"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { MinistryDetail, MinistryMember } from "@/lib/ministries";
import { formatPhone } from "@/lib/people";

export default function MinisterioPage() {
  const { id } = useParams<{ id: string }>();
  const [ministry, setMinistry] = useState<MinistryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const load = useCallback(
    () =>
      api<MinistryDetail>(`/ministries/${id}`)
        .then(setMinistry)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [id],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function act(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  function toggleFunction(member: MinistryMember, functionId: string) {
    const has = member.functions.some((f) => f.id === functionId);
    const next = has ? member.functions.filter((f) => f.id !== functionId).map((f) => f.id) : [...member.functions.map((f) => f.id), functionId];
    act(api(`/ministries/${id}/members/${member.id}`, { method: "PUT", body: { function_ids: next } }));
  }

  return (
    <>
      <Link href="/painel/ministerios" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Ministérios
      </Link>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!ministry ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <h1 className="title-large mt-2">{ministry.name}</h1>
          <p className="text-text-secondary mt-1">
            {ministry.parent ? `Departamento do ${ministry.parent.name}` : ministry.description ?? "Ministério"}
            {ministry.leaders.length > 0 && ` · liderança: ${ministry.leaders.join(", ")}`}
          </p>
          {ministry.departments.length > 0 && (
            <p className="footnote mt-2">
              Departamentos:{" "}
              {ministry.departments.map((d, i) => (
                <span key={d.id}>
                  {i > 0 && ", "}
                  <Link href={`/painel/ministerios/${d.id}`} className="text-accent-text">
                    {d.name}
                  </Link>
                </span>
              ))}
            </p>
          )}

          <section className="mt-8">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
              <h2 className="title-2">Pessoas</h2>
              {ministry.can_edit && (
                <Button size="small" variant="secondary" onClick={() => setAdding(true)}>
                  <Icon name="plus" size={16} />
                  Adicionar pessoa
                </Button>
              )}
            </div>
            {ministry.members === null ? (
              <p className="text-text-secondary">Você serve neste ministério. A lista de pessoas fica com a liderança.</p>
            ) : (
              <div className="overflow-x-auto rounded-card bg-surface shadow-card">
                <table className="w-full text-left">
                  <tbody>
                    {ministry.members.map((m) => {
                      const leader = ministry.leader_ids.includes(m.id);
                      return (
                        <tr key={m.id} className="border-t border-separator/70 first:border-t-0 align-top">
                          <td className="px-4 py-3 min-w-[180px]">
                            <Link href={`/painel/pessoas/${m.id}`} className="font-medium hover:underline underline-offset-4">
                              {m.name}
                            </Link>
                            <span className="block footnote text-text-secondary">
                              {leader ? "Líder" : "Serve"} desde {new Date(m.joined_on + "T12:00:00").toLocaleDateString("pt-BR")}
                              {m.phone && ` · ${formatPhone(m.phone)}`}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap gap-1.5">
                              {ministry.functions.map((f) => {
                                const on = m.functions.some((x) => x.id === f.id);
                                return ministry.can_edit ? (
                                  <button
                                    key={f.id}
                                    type="button"
                                    aria-pressed={on}
                                    onClick={() => toggleFunction(m, f.id)}
                                    className={cn("min-h-[32px] rounded-full px-3 footnote transition-colors", on ? "bg-accent text-on-accent" : "bg-fill text-text-secondary")}
                                  >
                                    {f.name}
                                  </button>
                                ) : on ? (
                                  <span key={f.id} className="rounded-full bg-fill px-3 py-1 footnote">
                                    {f.name}
                                  </span>
                                ) : null;
                              })}
                              {ministry.functions.length === 0 && <span className="footnote text-text-secondary">Sem funções cadastradas</span>}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-right whitespace-nowrap">
                            {ministry.can_manage && (
                              <Button
                                size="small"
                                variant="plain"
                                onClick={() => act(api(`/ministries/${id}/leaders${leader ? `/${m.id}` : ""}`, leader ? { method: "DELETE" } : { method: "POST", body: { person_id: m.id } }))}
                              >
                                {leader ? "Tirar da liderança" : "Tornar líder"}
                              </Button>
                            )}
                            {ministry.can_edit && !leader && (
                              <Button size="small" variant="plain" className="text-danger" onClick={() => window.confirm(`Tirar ${m.name} do ministério?`) && act(api(`/ministries/${id}/members/${m.id}`, { method: "DELETE" }))}>
                                Tirar
                              </Button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                    {ministry.members.length === 0 && (
                      <tr>
                        <td className="px-4 py-8 text-center text-text-secondary">Ninguém neste ministério ainda.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
            {ministry.can_edit && ministry.functions.length > 0 && <p className="footnote text-text-secondary mt-2 px-1">Toque numa função para ligar ou desligar. As escalas só sugerem a pessoa nas funções ligadas.</p>}
          </section>

          {ministry.can_edit && ministry.all_functions && <Functions ministryId={id} functions={ministry.all_functions} onChange={load} />}
          <AddSheet ministry={ministry} open={adding} onClose={() => setAdding(false)} onDone={load} />
        </>
      )}
    </>
  );
}

function Functions({ ministryId, functions, onChange }: { ministryId: string; functions: { id: string; name: string; is_active: boolean }[]; onChange: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  async function call(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await onChange();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    }
  }
  return (
    <section className="mt-10 max-w-lg rounded-card bg-surface p-5 shadow-card">
      <h2 className="title-3">Funções</h2>
      <p className="footnote text-text-secondary mt-1">Ex.: voz, guitarra, som, recepção. Desligue uma função que não é mais usada; as escalas antigas continuam com ela.</p>
      {error && <Notice tone="error" title={error} className="mt-3" />}
      <ul className="mt-3 divide-y divide-separator/70">
        {functions.map((f) => (
          <li key={f.id} className="flex min-h-[48px] items-center justify-between">
            <span className={f.is_active ? undefined : "text-text-secondary line-through"}>{f.name}</span>
            <Toggle label={`${f.name}: ativa`} checked={f.is_active} onChange={(v) => call(api(`/ministries/${ministryId}/functions/${f.id}`, { method: "PATCH", body: { is_active: v } }))} />
          </li>
        ))}
      </ul>
      <div className="mt-3 flex items-end gap-3">
        <TextField label="Nova função" value={name} onChange={(e) => setName(e.target.value)} className="flex-1" />
        <Button
          variant="secondary"
          disabled={name.trim().length < 2}
          onClick={() => {
            call(api(`/ministries/${ministryId}/functions`, { method: "POST", body: { name } }));
            setName("");
          }}
        >
          Adicionar
        </Button>
      </div>
    </section>
  );
}

function AddSheet({ ministry, open, onClose, onDone }: { ministry: MinistryDetail; open: boolean; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<{ id: string; name: string; member: boolean }[]>([]);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || query.trim().length < 2) return;
    const timer = setTimeout(() => {
      api<{ id: string; name: string; member: boolean }[]>(`/ministries/${ministry.id}/candidates?q=${encodeURIComponent(query)}`)
        .then(setResults)
        .catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, open, ministry.id]);

  async function add(personId: string) {
    setError(null);
    try {
      await api(`/ministries/${ministry.id}/members`, { method: "POST", body: { person_id: personId, function_ids: [...chosen] } });
      await onDone();
      setQuery("");
      setResults([]);
      setChosen(new Set());
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível adicionar.");
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title={`Adicionar ao ${ministry.name}`}>
      <div className="space-y-4">
        {ministry.functions.length > 0 && (
          <div>
            <p className="footnote font-medium text-text-secondary mb-1.5 px-1">Funções</p>
            <div className="flex flex-wrap gap-1.5">
              {ministry.functions.map((f) => {
                const on = chosen.has(f.id);
                return (
                  <button
                    key={f.id}
                    type="button"
                    aria-pressed={on}
                    onClick={() =>
                      setChosen((s) => {
                        const next = new Set(s);
                        if (on) next.delete(f.id);
                        else next.add(f.id);
                        return next;
                      })
                    }
                    className={cn("min-h-[36px] rounded-full px-3 footnote", on ? "bg-accent text-on-accent" : "bg-fill")}
                  >
                    {f.name}
                  </button>
                );
              })}
            </div>
          </div>
        )}
        <SearchField value={query} onChange={setQuery} placeholder="Nome de quem já tem cadastro" label="Buscar pessoa" />
        {error && <Notice tone="error" title={error} />}
        <ul className="divide-y divide-separator/70">
          {(query.trim().length < 2 ? [] : results).map((p) => (
            <li key={p.id} className="flex min-h-[52px] items-center justify-between gap-3 py-2">
              <span>{p.name}</span>
              {p.member ? (
                <span className="footnote text-text-secondary">Já serve aqui</span>
              ) : (
                <Button size="small" onClick={() => add(p.id)}>
                  Adicionar
                </Button>
              )}
            </li>
          ))}
        </ul>
      </div>
    </Sheet>
  );
}
