"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { api, ApiError } from "@/lib/api";

type TestOrder = { code: string; token: string; email: string; people: number; present: number };

/** "Teste geral": a whole registration to rehearse e-mail, QR and door before opening (ported from EVENTMER). */
export function EventTest({ slug, canEdit }: { slug: string; canEdit: boolean }) {
  const [orders, setOrders] = useState<TestOrder[]>([]);
  const [notice, setNotice] = useState<{ tone: "success" | "error" | "info"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    () =>
      api<TestOrder[]>(`/events/${slug}/test-registrations`)
        .then(setOrders)
        .catch(() => setOrders([])),
    [slug],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function run<T>(promise: Promise<T>, ok: (r: T) => string) {
    setBusy(true);
    setNotice(null);
    try {
      const result = await promise;
      setNotice({ tone: "success", text: ok(result) });
      await load();
    } catch (e) {
      setNotice({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível concluir." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="max-w-2xl space-y-4">
      <div className="rounded-card bg-surface p-5 shadow-card">
        <h2 className="title-3">Ensaie antes de abrir</h2>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-text-secondary">
          <li>Crie uma inscrição de teste: três pessoas, uma delas com atendimento prioritário. O ingresso chega no seu e-mail.</li>
          <li>Na Recepção, leia um dos QR Codes pelo celular.</li>
          <li>Apague os testes: as vagas voltam e as entradas de teste somem.</li>
        </ol>
        <p className="footnote text-text-secondary mt-3">Funciona mesmo com o evento em rascunho. Testes não contam para lembretes, planilha nem números.</p>
        {notice && <Notice tone={notice.tone} title={notice.text} className="mt-3" />}
        {canEdit && (
          <div className="mt-4 flex flex-wrap gap-2">
            <Button loading={busy} onClick={() => run(api<{ email: string }>(`/events/${slug}/test-registration`, { method: "POST" }), (r) => `Inscrição de teste criada. O ingresso foi para ${r.email}.`)}>
              Criar inscrição de teste
            </Button>
            {orders.length > 0 && (
              <Button
                variant="secondary"
                className="text-danger"
                disabled={busy}
                onClick={() => window.confirm("Apagar todas as inscrições de teste?") && run(api<{ removed: number }>(`/events/${slug}/test-registrations`, { method: "DELETE" }), (r) => `${r.removed} inscrição(ões) de teste apagada(s).`)}
              >
                Apagar testes
              </Button>
            )}
          </div>
        )}
      </div>
      {orders.length > 0 && (
        <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
          {orders.map((o) => (
            <li key={o.code} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
              <span>
                <span className="font-mono">{o.code}</span>
                <span className="block footnote text-text-secondary">
                  {o.email} · {o.present} de {o.people} entraram
                </span>
              </span>
              <a href={`/ingresso/${o.token}`} target="_blank" rel="noreferrer" className="text-accent-text">
                Ver ingressos
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
