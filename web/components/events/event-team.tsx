"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";

type Member = { id: string; name: string; level: Level; level_label: string };
type Level = "admin" | "producao" | "recepcao";
type Candidate = { id: string; name: string; has_account: boolean; in_team: boolean };

const LEVELS: { value: Level; label: string; hint: string }[] = [
  { value: "recepcao", label: "Recepção", hint: "Só faz o check-in na porta." },
  { value: "producao", label: "Produção", hint: "Vê inscritos, reenvia ingressos e acompanha os números." },
  { value: "admin", label: "Administração", hint: "Configura o evento, os e-mails, a equipe e os lembretes." },
];

/** The team of one event (ported from EVENTMER's "Equipe"). */
export function EventTeam({ slug }: { slug: string }) {
  const [members, setMembers] = useState<Member[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Member[]>(`/events/${slug}/team`)
        .then(setMembers)
        .catch(() => setMembers([])),
    [slug],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function act(promise: Promise<Member[]>) {
    setError(null);
    try {
      setMembers(await promise);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  return (
    <section className="max-w-3xl">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <p className="text-text-secondary">A secretaria, os pastores e a liderança do ministério do evento já têm acesso. Aqui entram os voluntários deste evento.</p>
        <Button size="small" onClick={() => setAdding(true)}>
          <Icon name="plus" size={16} />
          Adicionar pessoa
        </Button>
      </div>
      {error && <Notice tone="error" title={error} className="mt-4" />}
      {!members ? (
        <div className="grid place-items-center py-12 text-text-secondary">
          <Spinner />
        </div>
      ) : (
        <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
          {members.map((m) => (
            <li key={m.id} className="flex min-h-[60px] flex-wrap items-center justify-between gap-3 px-4 py-2">
              <span className="font-medium">{m.name}</span>
              <span className="flex items-center gap-2">
                <SelectField label={`Nível de ${m.name}`} value={m.level} onChange={(e) => act(api<Member[]>(`/events/${slug}/team/${m.id}`, { method: "PUT", body: { level: e.target.value } }))} className="[&_label]:sr-only">
                  {LEVELS.map((l) => (
                    <option key={l.value} value={l.value}>
                      {l.label}
                    </option>
                  ))}
                </SelectField>
                <Button size="small" variant="plain" className="text-danger" onClick={() => window.confirm(`Tirar ${m.name} da equipe?`) && act(api<Member[]>(`/events/${slug}/team/${m.id}`, { method: "DELETE" }))}>
                  Tirar
                </Button>
              </span>
            </li>
          ))}
          {members.length === 0 && <li className="px-4 py-8 text-center text-text-secondary">Ninguém na equipe deste evento ainda.</li>}
        </ul>
      )}
      <ul className="mt-4 space-y-1 footnote text-text-secondary px-1">
        {LEVELS.map((l) => (
          <li key={l.value}>
            <strong className="font-medium text-text">{l.label}:</strong> {l.hint}
          </li>
        ))}
      </ul>
      <AddSheet slug={slug} open={adding} onClose={() => setAdding(false)} onAdded={(list) => setMembers(list)} />
    </section>
  );
}

function AddSheet({ slug, open, onClose, onAdded }: { slug: string; open: boolean; onClose: () => void; onAdded: (list: Member[]) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Candidate[]>([]);
  const [level, setLevel] = useState<Level>("recepcao");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || query.trim().length < 2) return;
    const timer = setTimeout(() => {
      api<Candidate[]>(`/events/${slug}/team/candidates?q=${encodeURIComponent(query)}`)
        .then(setResults)
        .catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, open, slug]);

  async function add(id: string) {
    setError(null);
    try {
      onAdded(await api<Member[]>(`/events/${slug}/team`, { method: "POST", body: { person_id: id, level } }));
      setQuery("");
      setResults([]);
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível adicionar.");
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Adicionar à equipe">
      <div className="space-y-4">
        <SelectField label="Nível" value={level} onChange={(e) => setLevel(e.target.value as Level)} hint={LEVELS.find((l) => l.value === level)?.hint}>
          {LEVELS.map((l) => (
            <option key={l.value} value={l.value}>
              {l.label}
            </option>
          ))}
        </SelectField>
        <SearchField value={query} onChange={setQuery} placeholder="Nome de quem já tem cadastro" label="Buscar pessoa" />
        {error && <Notice tone="error" title={error} />}
        <ul className="divide-y divide-separator/70">
          {(query.trim().length < 2 ? [] : results).map((c) => (
            <li key={c.id} className="flex min-h-[52px] items-center justify-between gap-3 py-2">
              <span>
                {c.name}
                {!c.has_account && <span className="block footnote text-text-secondary">Ainda não entrou no app</span>}
              </span>
              {c.in_team ? (
                <span className="footnote text-text-secondary">Já está na equipe</span>
              ) : (
                <Button size="small" disabled={!c.has_account} onClick={() => add(c.id)}>
                  Adicionar
                </Button>
              )}
            </li>
          ))}
        </ul>
        <p className="footnote text-text-secondary">A pessoa recebe um e-mail e entra com o próprio e-mail, sem senha.</p>
      </div>
    </Sheet>
  );
}
