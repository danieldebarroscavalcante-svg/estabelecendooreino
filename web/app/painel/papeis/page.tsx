"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError, can } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useSession } from "@/lib/session";

type Role = { key: string; name: string; sensitive: boolean; requires_mfa: boolean; implicit: boolean; allowed_scopes: string[] };
type Assignment = { id: string; account_id: string; person_name: string; role: string; role_name: string; scope_type: string; scope_id: number | null; status: string };
type Account = { account_id: string; name: string; email: string };

export default function PapeisPage() {
  const { me } = useSession();
  const [roles, setRoles] = useState<Role[]>([]);
  const [assignments, setAssignments] = useState<Assignment[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const load = useCallback(
    () =>
      Promise.all([api<{ roles: Role[] }>("/access/catalog"), api<Assignment[]>("/access/assignments")])
        .then(([catalog, list]) => {
          setRoles(catalog.roles.filter((r) => !r.implicit));
          setAssignments(list);
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  async function act(path: string, method: string) {
    setError(null);
    try {
      await api(path, { method });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  const pending = assignments?.filter((a) => a.status === "pending") ?? [];
  const active = assignments?.filter((a) => a.status === "active") ?? [];
  const canWrite = can(me, "access_admin.write");
  const canApprove = can(me, "access_admin.approve");

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="title-large">Papéis e acesso</h1>
          <p className="text-text-secondary mt-1">Quem pode ver e fazer o quê. Papéis de tesouraria, conselho fiscal e pastorais esperam a aprovação do pastor presidente.</p>
        </div>
        {canWrite && <Button onClick={() => setAdding(true)}>Atribuir papel</Button>}
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!assignments ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : (
        <>
          {pending.length > 0 && (
            <section className="mt-8">
              <h2 className="title-2 mb-3">Aguardando aprovação</h2>
              <div className="space-y-3">
                {pending.map((a) => (
                  <Card key={a.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                    <div>
                      <p className="headline">{a.person_name}</p>
                      <p className="footnote text-text-secondary">{a.role_name}</p>
                    </div>
                    <div className="flex gap-2">
                      {canApprove && a.account_id !== me.account_id && <Button size="small" onClick={() => act(`/access/assignments/${a.id}/approve`, "POST")}>Aprovar</Button>}
                      {canWrite && (
                        <Button size="small" variant="destructive" onClick={() => act(`/access/assignments/${a.id}`, "DELETE")}>
                          Recusar
                        </Button>
                      )}
                    </div>
                  </Card>
                ))}
              </div>
            </section>
          )}
          <section className="mt-8">
            <h2 className="title-2 mb-3">Papéis ativos</h2>
            <div className="overflow-x-auto rounded-card bg-surface shadow-card">
              <table className="w-full text-left">
                <thead className="footnote text-text-secondary">
                  <tr>
                    <th className="px-4 py-3 font-medium">Pessoa</th>
                    <th className="px-4 py-3 font-medium">Papel</th>
                    <th className="px-4 py-3 font-medium">Escopo</th>
                    <th className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody>
                  {active.map((a) => (
                    <tr key={a.id} className="border-t border-separator/70">
                      <td className="px-4 py-3">{a.person_name}</td>
                      <td className="px-4 py-3">{a.role_name}</td>
                      <td className="px-4 py-3 text-text-secondary">{a.scope_type === "church" ? "Igreja inteira" : `${a.scope_type} ${a.scope_id}`}</td>
                      <td className="px-4 py-3 text-right">
                        {canWrite && !(a.account_id === me.account_id && roles.find((r) => r.key === a.role)?.sensitive) && (
                          <Button size="small" variant="plain" className="text-danger" onClick={() => act(`/access/assignments/${a.id}`, "DELETE")}>
                            Remover
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {active.length === 0 && (
                    <tr>
                      <td colSpan={4} className="px-4 py-6 text-center text-text-secondary">
                        Nenhum papel ativo ainda.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
      <AssignSheet open={adding} roles={roles} onClose={() => setAdding(false)} onDone={load} />
    </>
  );
}

function AssignSheet({ open, roles, onClose, onDone }: { open: boolean; roles: Role[]; onClose: () => void; onDone: () => Promise<void> }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Account[]>([]);
  const [account, setAccount] = useState<Account | null>(null);
  const [role, setRole] = useState<Role | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const timer = setTimeout(() => {
      api<Account[]>(`/access/accounts?q=${encodeURIComponent(query)}`).then(setResults).catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, open]);

  function close() {
    setAccount(null);
    setRole(null);
    setQuery("");
    setError(null);
    onClose();
  }

  async function submit() {
    if (!account || !role) return;
    setBusy(true);
    setError(null);
    try {
      await api("/access/assignments", { method: "POST", body: { account_id: account.account_id, role: role.key, scope_type: "church" } });
      await onDone();
      close();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível atribuir.");
    } finally {
      setBusy(false);
    }
  }

  const churchRoles = roles.filter((r) => r.allowed_scopes.includes("church"));
  const scopedRoles = roles.filter((r) => !r.allowed_scopes.includes("church"));

  return (
    <Sheet open={open} onClose={close} title="Atribuir papel">
      {!account ? (
        <>
          <SearchField value={query} onChange={setQuery} placeholder="Nome ou e-mail" label="Buscar pessoa" />
          <ul className="mt-3 divide-y divide-separator/70">
            {results.map((a) => (
              <li key={a.account_id}>
                <button type="button" onClick={() => setAccount(a)} className="w-full min-h-[52px] px-1 py-2 text-left hover:bg-fill rounded-[10px]">
                  <span className="block">{a.name}</span>
                  <span className="block footnote text-text-secondary">{a.email}</span>
                </button>
              </li>
            ))}
            {results.length === 0 && <li className="py-6 text-center text-text-secondary footnote">Ninguém encontrado. A pessoa precisa ter entrado no app ao menos uma vez.</li>}
          </ul>
        </>
      ) : (
        <>
          <p className="headline">{account.name}</p>
          <p className="footnote text-text-secondary">{account.email}</p>
          <fieldset className="mt-5">
            <legend className="footnote text-text-secondary mb-2">Papel na igreja inteira</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {churchRoles.map((r) => (
                <button key={r.key} type="button" onClick={() => setRole(r)} aria-pressed={role?.key === r.key} className={cn("min-h-[48px] rounded-control px-3 text-left border-2 transition-colors", role?.key === r.key ? "border-accent bg-fill" : "border-transparent bg-surface-raised")}>
                  {r.name}
                  {r.sensitive && <span className="block caption text-text-secondary">precisa do pastor presidente</span>}
                </button>
              ))}
            </div>
          </fieldset>
          <p className="footnote text-text-secondary mt-4">{scopedRoles.map((r) => r.name).join(", ")}: disponíveis quando os MER HOME e os ministérios forem cadastrados (marcos M3 e M4).</p>
          {error && <Notice tone="error" title={error} className="mt-4" />}
          <div className="mt-6 grid grid-cols-2 gap-2">
            <Button variant="secondary" onClick={() => setAccount(null)}>
              Trocar pessoa
            </Button>
            <Button disabled={!role} loading={busy} onClick={submit}>
              Atribuir
            </Button>
          </div>
        </>
      )}
    </Sheet>
  );
}
