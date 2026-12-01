"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { buttonClass } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError, canChurch } from "@/lib/api";
import { formatPhone, type PersonSummary, type Status } from "@/lib/people";
import { useSession } from "@/lib/session";

const PAGE = 50;

export default function PessoasPage() {
  const { me } = useSession();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [statuses, setStatuses] = useState<Status[]>([]);
  const [page, setPage] = useState(0);
  const [result, setResult] = useState<{ total: number; items: PersonSummary[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const canWrite = canChurch(me, "people.write");
  const canExport = canChurch(me, "people.export");
  const [pending, setPending] = useState(0);

  useEffect(() => {
    if (canWrite) api<{ pending: number }>("/people/reviews/count").then((r) => setPending(r.pending)).catch(() => undefined);
  }, [canWrite]);

  useEffect(() => {
    api<Status[]>("/people/statuses").then(setStatuses).catch(() => setStatuses([]));
  }, []);

  useEffect(() => {
    const params = new URLSearchParams({ q: query, limit: String(PAGE), offset: String(page * PAGE) });
    if (status) params.set("status", status);
    const timer = setTimeout(() => {
      api<{ total: number; items: PersonSummary[] }>(`/people?${params}`)
        .then((r) => {
          setResult(r);
          setError(null);
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, status, page]);

  const exportHref = `/api/v1/people/export.csv?${new URLSearchParams({ q: query, ...(status ? { status } : {}) })}`;
  const limited = result?.items.some((p) => p.status === null) ?? false;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="title-large">Pessoas</h1>
          <p className="text-text-secondary mt-1">{result ? `${result.total} ${result.total === 1 ? "pessoa" : "pessoas"}` : "Cadastro da igreja"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canWrite && (
            <Link href="/painel/pessoas/novos" className={buttonClass("secondary")}>
              Novos cadastros
              {pending > 0 && <span className="rounded-full bg-accent px-2 py-0.5 text-[0.8125rem] leading-none text-on-accent">{pending}</span>}
            </Link>
          )}
          {canWrite && (
            <Link href="/painel/pessoas/campanha" className={buttonClass("secondary")}>
              Campanha
            </Link>
          )}
          {canWrite && (
            <Link href="/painel/pessoas/configuracoes" className={buttonClass("secondary")}>
              <Icon name="settings" size={18} />
              Configurar
            </Link>
          )}
          {canExport && (
            <a href={exportHref} className={buttonClass("secondary")} download>
              <Icon name="download" size={18} />
              Exportar
            </a>
          )}
          {canWrite && (
            <Link href="/painel/pessoas/nova" className={buttonClass("primary")}>
              <Icon name="plus" size={18} />
              Nova pessoa
            </Link>
          )}
        </div>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-[1fr_220px] sm:items-end">
        <SearchField
          value={query}
          onChange={(v) => {
            setQuery(v);
            setPage(0);
          }}
          placeholder="Nome, apelido, telefone, e-mail ou CPF"
          label="Buscar pessoa"
        />
        {!limited && (
          <SelectField
            label="Situação"
            surface="canvas"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(0);
            }}
          >
            <option value="">Todas</option>
            {statuses.map((s) => (
              <option key={s.key} value={s.key}>
                {s.name}
              </option>
            ))}
          </SelectField>
        )}
      </div>

      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!result && !error ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : result ? (
        <div className="mt-6 overflow-x-auto rounded-card bg-surface shadow-card">
          <table className="w-full text-left">
            <thead className="footnote text-text-secondary">
              <tr>
                <th className="px-4 py-3 font-medium">Nome</th>
                {limited ? <th className="px-4 py-3 font-medium">CPF</th> : <th className="px-4 py-3 font-medium">Situação</th>}
                {!limited && <th className="px-4 py-3 font-medium hidden md:table-cell">Celular</th>}
                {!limited && <th className="px-4 py-3 font-medium hidden lg:table-cell">E-mail</th>}
              </tr>
            </thead>
            <tbody>
              {result.items.map((p) => (
                <tr key={p.id} className="border-t border-separator/70 hover:bg-fill/60">
                  <td className="px-4 py-3">
                    {limited ? (
                      p.name
                    ) : (
                      <Link href={`/painel/pessoas/${p.id}`} className="font-medium hover:underline underline-offset-4">
                        {p.name}
                      </Link>
                    )}
                  </td>
                  {limited ? <td className="px-4 py-3 text-text-secondary">{p.cpf ?? "—"}</td> : <td className="px-4 py-3 text-text-secondary">{p.status}</td>}
                  {!limited && <td className="px-4 py-3 text-text-secondary hidden md:table-cell">{p.phone ? formatPhone(p.phone) : "—"}</td>}
                  {!limited && <td className="px-4 py-3 text-text-secondary hidden lg:table-cell truncate max-w-[260px]">{p.email ?? "—"}</td>}
                </tr>
              ))}
              {result.items.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-10 text-center text-text-secondary">
                    {query || status ? "Ninguém encontrado com essa busca." : "Nenhuma pessoa cadastrada ainda."}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      ) : null}

      {result && result.total > PAGE && (
        <div className="mt-4 flex items-center justify-between">
          <button type="button" className={buttonClass("secondary", "small")} disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
            Anteriores
          </button>
          <span className="footnote text-text-secondary">
            {page * PAGE + 1}–{Math.min((page + 1) * PAGE, result.total)} de {result.total}
          </span>
          <button type="button" className={buttonClass("secondary", "small")} disabled={(page + 1) * PAGE >= result.total} onClick={() => setPage((p) => p + 1)}>
            Próximas
          </button>
        </div>
      )}
    </>
  );
}
