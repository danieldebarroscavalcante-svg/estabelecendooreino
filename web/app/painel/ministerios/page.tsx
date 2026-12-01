"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import type { MinistrySummary } from "@/lib/ministries";

export default function MinisteriosPage() {
  const [data, setData] = useState<{ can_manage: boolean; items: MinistrySummary[] } | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<{ can_manage: boolean; items: MinistrySummary[] }>("/ministries")
        .then(setData)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  const main = data?.items.filter((m) => !m.parent) ?? [];
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="title-large">Ministérios</h1>
          <p className="text-text-secondary mt-1">Funções e pessoas de cada ministério. As escalas usam as funções de cada pessoa.</p>
        </div>
        {data?.can_manage && <Button onClick={() => setCreating(true)}>Novo ministério</Button>}
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!data ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((m) => (
            <Link key={m.id} href={`/painel/ministerios/${m.id}`} className="group">
              <article className={`h-full rounded-card bg-surface p-5 shadow-card transition-transform duration-200 ease-apple group-hover:-translate-y-0.5 ${m.is_active ? "" : "opacity-60"}`}>
                <p className="caption uppercase tracking-wider text-accent-text font-semibold">{m.parent ? `Departamento · ${m.parent.name}` : "Ministério"}</p>
                <h2 className="title-2 mt-1">{m.name}</h2>
                {m.description && <p className="footnote text-text-secondary mt-1">{m.description}</p>}
                <p className="footnote mt-3">
                  {m.members ?? 0} {m.members === 1 ? "pessoa" : "pessoas"}
                  {m.leaders.length > 0 && <span className="text-text-secondary"> · liderança: {m.leaders.join(", ")}</span>}
                </p>
                {m.functions.length > 0 && <p className="footnote text-text-secondary mt-1">Funções: {m.functions.map((f) => f.name).join(", ")}</p>}
              </article>
            </Link>
          ))}
        </div>
      )}
      {data && <NewSheet open={creating} parents={main} onClose={() => setCreating(false)} onDone={load} />}
    </>
  );
}

function NewSheet({ open, parents, onClose, onDone }: { open: boolean; parents: MinistrySummary[]; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [parent, setParent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await api("/ministries", { method: "POST", body: { name, description: description || null, parent_id: parent || null } });
      await onDone();
      setName("");
      setDescription("");
      setParent("");
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Novo ministério">
      <div className="space-y-5">
        <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} />
        <TextField label="Descrição" hint="Opcional" value={description} onChange={(e) => setDescription(e.target.value)} />
        <SelectField label="Fica dentro de" value={parent} onChange={(e) => setParent(e.target.value)} hint="Escolha um ministério para criar um departamento dele">
          <option value="">Nenhum: é um ministério</option>
          {parents.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </SelectField>
        {error && <Notice tone="error" title={error} />}
        <Button block loading={busy} disabled={name.trim().length < 2} onClick={submit}>
          Criar
        </Button>
      </div>
    </Sheet>
  );
}
