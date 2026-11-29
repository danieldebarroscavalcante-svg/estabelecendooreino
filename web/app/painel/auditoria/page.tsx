"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";

type Entry = { id: number; occurred_at: string; actor_account_id: number | null; actor_name: string | null; action: string; entity: string; entity_id: number | null; sensitivity: string };

const ACTIONS: Record<string, string> = {
  "auth.primary": "Confirmou o e-mail",
  "auth.session": "Entrou",
  "auth.refresh_reuse": "Sessão encerrada por segurança",
  "account.create": "Criou a conta",
  "mfa.enable": "Ativou a verificação em duas etapas",
  "mfa.recovery_used": "Usou um código de recuperação",
  "role.assign": "Atribuiu papel",
  "role.request": "Pediu papel sensível",
  "role.approve": "Aprovou papel",
  "role.revoke": "Removeu papel",
  "role.bootstrap": "Criou o primeiro pastor presidente",
  "consent.grant": "Deu consentimento",
  "consent.revoke": "Retirou consentimento",
  "privacy.export": "Baixou os próprios dados",
  "privacy.request.exclusao": "Pediu exclusão",
  "privacy.request.correcao": "Pediu correção",
  "privacy.request.acesso": "Pediu acesso",
  "privacy.request.approve": "Concluiu pedido LGPD",
  "privacy.request.reject": "Recusou pedido LGPD",
};

export default function AuditoriaPage() {
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [more, setMore] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    (before?: number) =>
      api<Entry[]>(`/audit?limit=100${before ? `&before_id=${before}` : ""}`)
        .then((page) => {
          setEntries((current) => (before && current ? [...current, ...page] : page));
          setMore(page.length === 100);
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  return (
    <>
      <h1 className="title-large">Auditoria</h1>
      <p className="text-text-secondary mt-1">Quem fez o quê e quando. Os registros não podem ser alterados nem apagados, e nunca guardam o conteúdo de dados sensíveis.</p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!entries ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : (
        <div className="mt-6 overflow-x-auto rounded-card bg-surface shadow-card">
          <table className="w-full text-left footnote">
            <thead className="text-text-secondary">
              <tr>
                <th className="px-4 py-3 font-medium">Quando</th>
                <th className="px-4 py-3 font-medium">Ação</th>
                <th className="px-4 py-3 font-medium">Quem</th>
                <th className="px-4 py-3 font-medium">Registro</th>
                <th className="px-4 py-3 font-medium">Tipo</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e) => (
                <tr key={e.id} className="border-t border-separator/70">
                  <td className="px-4 py-2.5 whitespace-nowrap tabular-nums">{new Date(e.occurred_at).toLocaleString("pt-BR")}</td>
                  <td className="px-4 py-2.5">{ACTIONS[e.action] ?? e.action}</td>
                  <td className="px-4 py-2.5">{e.actor_name ?? (e.actor_account_id ? `Conta ${e.actor_account_id}` : "Sistema")}</td>
                  <td className="px-4 py-2.5">
                    {e.entity}
                    {e.entity_id ? ` #${e.entity_id}` : ""}
                  </td>
                  <td className="px-4 py-2.5 text-text-secondary">{e.sensitivity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {entries && more && (
        <Button variant="secondary" className="mt-4" onClick={() => load(entries.at(-1)?.id)}>
          Carregar mais
        </Button>
      )}
    </>
  );
}
