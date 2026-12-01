"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { age, formatPhone, type Status } from "@/lib/people";

type ReviewPerson = { id: string; name: string; status: string; email: string | null; phone: string | null; birth_date: string | null; has_account: boolean; created_at: string };
type Review = {
  id: number;
  kind: "cadastro" | "visitante" | "duplicado";
  kind_label: string;
  source_label: string;
  status: string;
  created_at: string;
  person: ReviewPerson;
  matched: ReviewPerson | null;
  details: { how_found?: string; message?: string; registered_by?: string; linked_to_existing?: boolean };
};
type Filter = "pendente" | "confirmado" | "juntado" | "descartado";

const HOW_FOUND: Record<string, string> = {
  convite: "Alguém convidou",
  familia: "Tem família na igreja",
  redes_sociais: "Redes sociais",
  youtube: "YouTube",
  passando: "Passou em frente",
  evento: "Num evento",
  outro: "Outro",
};

export default function NovosCadastrosPage() {
  const [filter, setFilter] = useState<Filter>("pendente");
  const [items, setItems] = useState<Review[] | null>(null);
  const [statuses, setStatuses] = useState<Status[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Review[]>(`/people/reviews?status=${filter}`)
        .then(setItems)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [filter],
  );

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    api<Status[]>("/people/statuses").then((s) => setStatuses(s.filter((x) => x.is_active)));
  }, []);

  async function act(path: string, body: unknown, confirmText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setError(null);
    try {
      await api(path, { method: "POST", body });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  return (
    <>
      <Link href="/painel/pessoas" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Pessoas
      </Link>
      <h1 className="title-large mt-2">Novos cadastros</h1>
      <p className="text-text-secondary mt-1">Quem se cadastrou pelo app, foi cadastrado pela família ou deixou o contato como visitante. Confira e confirme a situação de cada pessoa.</p>
      <div className="mt-6 max-w-lg">
        <Segmented<Filter>
          label="Filtrar cadastros"
          value={filter}
          onChange={(f) => {
            setItems(null);
            setFilter(f);
          }}
          options={[
            { value: "pendente", label: "A conferir" },
            { value: "confirmado", label: "Confirmados" },
            { value: "juntado", label: "Juntados" },
            { value: "descartado", label: "Descartados" },
          ]}
        />
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!items ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : items.length === 0 ? (
        <p className="mt-8 rounded-card bg-surface p-8 text-center text-text-secondary shadow-card">{filter === "pendente" ? "Nenhum cadastro para conferir agora." : "Nada por aqui."}</p>
      ) : (
        <div className="mt-6 space-y-4">
          {items.map((item) => (
            <ReviewCard key={item.id} item={item} statuses={statuses} pending={filter === "pendente"} onAct={act} />
          ))}
        </div>
      )}
    </>
  );
}

function PersonBlock({ person, label }: { person: ReviewPerson; label: string }) {
  return (
    <div className="min-w-0 rounded-control bg-fill/60 p-3">
      <p className="caption uppercase tracking-[0.02em] text-text-secondary">{label}</p>
      <Link href={`/painel/pessoas/${person.id}`} className="headline hover:underline underline-offset-4">
        {person.name}
      </Link>
      <dl className="footnote text-text-secondary mt-1 space-y-0.5">
        <div>{person.status}{person.birth_date && ` · ${age(person.birth_date)} anos`}{person.has_account && " · usa o app"}</div>
        {person.phone && <div>{formatPhone(person.phone)}</div>}
        {person.email && <div className="truncate">{person.email}</div>}
        <div>Cadastrado em {new Date(person.created_at).toLocaleDateString("pt-BR")}</div>
      </dl>
    </div>
  );
}

function ReviewCard({ item, statuses, pending, onAct }: { item: Review; statuses: Status[]; pending: boolean; onAct: (path: string, body: unknown, confirmText?: string) => Promise<void> }) {
  const [statusKey, setStatusKey] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async (path: string, body: unknown, text?: string) => {
    setBusy(true);
    await onAct(path, body, text);
    setBusy(false);
  };
  const duplicate = item.kind === "duplicado" && item.matched;
  return (
    <article className="rounded-card bg-surface p-4 shadow-card">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <p className="headline">
          <span className={duplicate ? "text-warning" : "text-accent-text"}>{item.kind_label}</span>
          <span className="footnote text-text-secondary font-normal"> · {item.source_label}</span>
        </p>
        <time className="footnote text-text-secondary">{new Date(item.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</time>
      </header>
      <div className={`mt-3 grid gap-3 ${duplicate ? "sm:grid-cols-2" : ""}`}>
        <PersonBlock person={item.person} label={duplicate ? "Cadastro novo" : "Pessoa"} />
        {duplicate && item.matched && <PersonBlock person={item.matched} label="Cadastro que já existia" />}
      </div>
      {(item.details.how_found || item.details.message || item.details.registered_by || item.details.linked_to_existing) && (
        <ul className="footnote text-text-secondary mt-3 space-y-1">
          {item.details.how_found && <li>Como conheceu: {HOW_FOUND[item.details.how_found] ?? item.details.how_found}</li>}
          {item.details.message && <li>Recado: &ldquo;{item.details.message}&rdquo;</li>}
          {item.details.registered_by && <li>Cadastrado por {item.details.registered_by}</li>}
          {item.details.linked_to_existing && <li>Entrou no app com o e-mail que a secretaria já tinha cadastrado: a conta foi ligada a esse cadastro.</li>}
        </ul>
      )}
      {pending && (
        <div className="mt-4 flex flex-wrap items-end gap-2 border-t border-separator/70 pt-4">
          {duplicate ? (
            <>
              <Button size="small" disabled={busy} onClick={() => run(`/people/reviews/${item.id}/merge`, { keep: "existing" }, `Juntar no cadastro que já existia? O cadastro novo é apagado e o histórico dele passa para ${item.matched?.name}.`)}>
                Juntar no que já existia
              </Button>
              <Button size="small" variant="secondary" disabled={busy} onClick={() => run(`/people/reviews/${item.id}/merge`, { keep: "new" }, "Ficar com o cadastro novo? O que já existia é apagado e o histórico dele passa para o novo.")}>
                Ficar com o novo
              </Button>
              <Button size="small" variant="secondary" disabled={busy} onClick={() => run(`/people/reviews/${item.id}/confirm`, {})}>
                São pessoas diferentes
              </Button>
            </>
          ) : (
            <>
              <SelectField label="Situação" value={statusKey} onChange={(e) => setStatusKey(e.target.value)} className="w-52">
                <option value="">Manter ({item.person.status})</option>
                {statuses.map((s) => (
                  <option key={s.key} value={s.key}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
              <Button disabled={busy} onClick={() => run(`/people/reviews/${item.id}/confirm`, statusKey ? { status_key: statusKey } : {})}>
                Confirmar
              </Button>
            </>
          )}
          <Button
            size="small"
            variant="plain"
            className="text-danger ml-auto"
            disabled={busy}
            onClick={() => run(`/people/reviews/${item.id}/discard`, {}, item.person.has_account ? "Tirar da fila sem alterar o cadastro?" : "Descartar? Use para cadastros falsos ou de teste: os dados são apagados.")}
          >
            Descartar
          </Button>
        </div>
      )}
    </article>
  );
}
