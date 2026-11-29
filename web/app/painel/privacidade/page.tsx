"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextArea } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useSession } from "@/lib/session";

type DataRequest = { id: string; kind: string; status: string; details: string | null; due_at: string; created_at: string; person_name: string | null };

const KIND: Record<string, string> = { acesso: "Acesso", correcao: "Correção", exclusao: "Exclusão" };

export default function PedidosPage() {
  const { me } = useSession();
  const [status, setStatus] = useState<"aberto" | "concluido" | "recusado">("aberto");
  const [loaded, setLoaded] = useState<{ status: string; items: DataRequest[] } | null>(null);
  const items = loaded?.status === status ? loaded.items : null;
  const [error, setError] = useState<string | null>(null);
  const [resolving, setResolving] = useState<{ request: DataRequest; approve: boolean } | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    () =>
      api<DataRequest[]>(`/privacy/requests?status=${status}`)
        .then((list) => setLoaded({ status, items: list }))
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [status],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function resolve() {
    if (!resolving) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/privacy/requests/${resolving.request.id}/resolve`, { method: "POST", body: { approve: resolving.approve, note: note || null } });
      setResolving(null);
      setNote("");
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
      setResolving(null);
    } finally {
      setBusy(false);
    }
  }

  const seniorPastor = me.roles.includes("senior_pastor");

  return (
    <>
      <h1 className="title-large">Pedidos LGPD</h1>
      <p className="text-text-secondary mt-1">Pedidos dos titulares de dados. O prazo da lei é de 15 dias. Exclusões precisam do pastor presidente.</p>
      <div className="mt-6 max-w-md">
        <Segmented
          label="Situação"
          value={status}
          onChange={setStatus}
          options={[
            { value: "aberto", label: "Abertos" },
            { value: "concluido", label: "Concluídos" },
            { value: "recusado", label: "Recusados" },
          ]}
        />
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!items ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : items.length === 0 ? (
        <p className="mt-10 text-center text-text-secondary">Nenhum pedido aqui.</p>
      ) : (
        <div className="mt-6 space-y-3">
          {items.map((r) => {
            const overdue = r.status === "aberto" && new Date(r.due_at) < new Date();
            return (
              <Card key={r.id} className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="headline">
                      {KIND[r.kind] ?? r.kind} · {r.person_name}
                    </p>
                    <p className={cn("footnote", overdue ? "text-danger font-semibold" : "text-text-secondary")}>
                      {overdue ? "Prazo vencido em " : "Prazo: "}
                      {new Date(r.due_at).toLocaleDateString("pt-BR")}
                    </p>
                    {r.details && <p className="mt-2">{r.details}</p>}
                  </div>
                  {r.status === "aberto" && (
                    <div className="flex gap-2">
                      <Button size="small" disabled={r.kind === "exclusao" && !seniorPastor} onClick={() => setResolving({ request: r, approve: true })}>
                        {r.kind === "exclusao" ? "Aprovar exclusão" : "Concluir"}
                      </Button>
                      <Button size="small" variant="secondary" onClick={() => setResolving({ request: r, approve: false })}>
                        Recusar
                      </Button>
                    </div>
                  )}
                </div>
                {r.kind === "exclusao" && r.status === "aberto" && !seniorPastor && <p className="footnote text-text-secondary mt-2">Só o pastor presidente aprova exclusões.</p>}
              </Card>
            );
          })}
        </div>
      )}
      <Sheet open={!!resolving} onClose={() => setResolving(null)} title={resolving?.approve ? "Concluir pedido" : "Recusar pedido"}>
        {resolving?.approve && resolving.request.kind === "exclusao" && (
          <Notice tone="warning" title="Isto não pode ser desfeito.">
            Os dados de identificação de {resolving.request.person_name} serão apagados e a conta, desativada.
          </Notice>
        )}
        <TextArea label={resolving?.approve ? "Observação (opcional)" : "Motivo da recusa"} className="mt-4" value={note} onChange={(e) => setNote(e.target.value)} />
        <Button block size="large" className="mt-5" variant={resolving?.approve && resolving.request.kind === "exclusao" ? "destructive" : "primary"} loading={busy} disabled={!resolving?.approve && note.trim().length < 5} onClick={resolve}>
          Confirmar
        </Button>
      </Sheet>
    </>
  );
}
