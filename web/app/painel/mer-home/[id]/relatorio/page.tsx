"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { digits, formatPhone } from "@/lib/people";
import { cacheDraft, cachedDraft, flushReports, isOffline, pendingReports, queueReport } from "@/lib/report-queue";

type Draft = {
  cell: { id: string; name: string; meeting: string };
  label: string;
  held_on: string;
  already_sent: boolean;
  offering_amount: string | null;
  notes: string | null;
  people: { id: string; name: string; role: string; present: boolean }[];
};
type Visitor = { key: number; full_name: string; phone: string; contact_consent: boolean };

/**
 * The weekly report in under a minute (F1-21): everyone comes marked as last week, a tap fixes
 * who changed, visitors are one line each, and the report waits on the phone if the signal drops.
 */
export default function RelatorioPage() {
  const { id } = useParams<{ id: string }>();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [offlineDraft, setOfflineDraft] = useState(false);
  const [present, setPresent] = useState<Set<string>>(new Set());
  const [visitors, setVisitors] = useState<Visitor[]>([]);
  const [offering, setOffering] = useState("");
  const [notes, setNotes] = useState("");
  const [heldOn, setHeldOn] = useState("");
  const [clientId, setClientId] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ tone: "success" | "warning" | "error"; title: string; text?: string } | null>(null);
  const [queued, setQueued] = useState(0);

  function apply(d: Draft) {
    setDraft(d);
    setPresent(new Set(d.people.filter((p) => p.present).map((p) => p.id)));
    setHeldOn(d.held_on);
    setOffering(d.offering_amount ?? "");
    setNotes(d.notes ?? "");
    setVisitors([]);
    setClientId(crypto.randomUUID());
  }

  useEffect(() => {
    api<Draft>(`/cells/${id}/report`)
      .then((d) => {
        cacheDraft(id, d);
        apply(d);
      })
      .catch((e) => {
        const cached = cachedDraft<Draft>(id);
        if (cached && isOffline(e)) {
          setOfflineDraft(true);
          apply(cached);
        } else setResult({ tone: "error", title: e instanceof ApiError ? e.message : "Sem conexão e sem lista guardada neste celular." });
      });
    // The queue count comes from the first flush below (it runs right away).
    const sendWaiting = () =>
      flushReports().then((r) => {
        setQueued(pendingReports().length);
        if (r.sent) setResult({ tone: "success", title: r.sent === 1 ? "Relatório guardado foi enviado." : `${r.sent} relatórios guardados foram enviados.` });
        if (r.failed.length) setResult({ tone: "error", title: "Um relatório guardado foi recusado", text: r.failed.join(" · ") });
      });
    sendWaiting();
    window.addEventListener("online", sendWaiting);
    return () => window.removeEventListener("online", sendWaiting);
  }, [id]);

  const count = present.size + visitors.filter((v) => v.full_name.trim()).length;
  const visitorsOk = visitors.every((v) => v.full_name.trim().length >= 3 && (!digits(v.phone) || ([10, 11].includes(digits(v.phone).length) && v.contact_consent)));
  const sorted = useMemo(() => draft?.people ?? [], [draft]);

  function changeDate(value: string) {
    setHeldOn(value);
    if (!value) return;
    // Online, the presences of that date (or of the meeting before it) come from the server.
    const typed = visitors;
    api<Draft>(`/cells/${id}/report?held_on=${value}`)
      .then((d) => {
        apply(d);
        setVisitors(typed);
      })
      .catch(() => undefined);
  }

  function toggle(personId: string) {
    setPresent((s) => {
      const next = new Set(s);
      if (next.has(personId)) next.delete(personId);
      else next.add(personId);
      return next;
    });
  }

  async function submit() {
    if (!draft) return;
    setBusy(true);
    setResult(null);
    const body = {
      client_id: clientId,
      held_on: heldOn,
      present: [...present],
      visitors: visitors.filter((v) => v.full_name.trim()).map((v) => ({ full_name: v.full_name, phone: digits(v.phone) || null, contact_consent: v.contact_consent })),
      offering_amount: offering ? offering.replace(",", ".") : null,
      notes: notes || null,
    };
    try {
      await api(`/cells/${id}/reports`, { method: "POST", body });
      setResult({ tone: "success", title: "Relatório enviado. Obrigado!", text: `${count} presentes em ${new Date(heldOn + "T12:00:00").toLocaleDateString("pt-BR")}.` });
      setVisitors([]);
      setClientId(crypto.randomUUID());
    } catch (e) {
      if (isOffline(e)) {
        queueReport({ cellId: id, cellName: draft.cell.name, body });
        setQueued(pendingReports().length);
        setResult({ tone: "warning", title: "Sem internet agora", text: "O relatório ficou guardado neste celular e vai ser enviado sozinho quando a conexão voltar. Pode fechar esta tela." });
      } else setResult({ tone: "error", title: e instanceof ApiError ? e.message : "Não foi possível enviar." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-xl pb-28">
      <Link href={`/painel/mer-home/${id}`} className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        {draft?.cell.name ?? "Grupo"}
      </Link>
      <h1 className="title-large mt-2">Relatório</h1>
      {draft && (
        <p className="text-text-secondary mt-1">
          {draft.cell.meeting} · toque em quem faltou ou chegou
        </p>
      )}
      {offlineDraft && <Notice tone="warning" title="Sem internet: usando a lista guardada neste celular" className="mt-4" />}
      {queued > 0 && <Notice tone="warning" title={queued === 1 ? "1 relatório esperando conexão para ser enviado" : `${queued} relatórios esperando conexão`} className="mt-4" />}
      {result && (
        <Notice tone={result.tone} title={result.title} className="mt-4">
          {result.text}
        </Notice>
      )}
      {!draft ? (
        !result && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <div className="mt-5 rounded-card bg-surface p-4 shadow-card">
            <TextField
              label="Data do encontro"
              type="date"
              value={heldOn}
              onChange={(e) => changeDate(e.target.value)}
              hint={draft.already_sent && heldOn === draft.held_on ? "Já existe relatório desta data: enviar de novo corrige as presenças." : undefined}
            />
          </div>

          <ul className="mt-4 divide-y divide-separator/70 overflow-hidden rounded-card bg-surface shadow-card" aria-label="Presenças">
            {sorted.map((p) => {
              const on = present.has(p.id);
              return (
                <li key={p.id}>
                  <button type="button" role="checkbox" aria-checked={on} onClick={() => toggle(p.id)} className="flex min-h-[56px] w-full items-center gap-3 px-4 text-left active:bg-fill">
                    <span className={cn("grid h-7 w-7 shrink-0 place-items-center rounded-full border-2 transition-colors", on ? "border-accent bg-accent text-on-accent" : "border-separator")}>
                      {on && <Icon name="check" size={16} strokeWidth={2.6} />}
                    </span>
                    <span className={cn("min-w-0 flex-1 truncate", !on && "text-text-secondary")}>{p.name}</span>
                    {p.role === "visitante" && <span className="footnote text-text-secondary">visitante</span>}
                  </button>
                </li>
              );
            })}
          </ul>

          <section className="mt-4 space-y-3">
            {visitors.map((v, i) => (
              <div key={v.key} className="space-y-3 rounded-card bg-surface p-4 shadow-card">
                <div className="flex items-center justify-between">
                  <p className="headline">Visitante {i + 1}</p>
                  <button type="button" className="footnote text-danger" onClick={() => setVisitors((list) => list.filter((x) => x.key !== v.key))}>
                    Tirar
                  </button>
                </div>
                <TextField label="Nome completo" value={v.full_name} onChange={(e) => setVisitors((list) => list.map((x) => (x.key === v.key ? { ...x, full_name: e.target.value } : x)))} autoComplete="off" />
                <TextField
                  label="Celular"
                  hint="Opcional"
                  type="tel"
                  inputMode="tel"
                  value={v.phone}
                  onChange={(e) => setVisitors((list) => list.map((x) => (x.key === v.key ? { ...x, phone: formatPhone(e.target.value) } : x)))}
                />
                {digits(v.phone) && (
                  <CheckField
                    label="A pessoa autorizou a igreja a procurá-la"
                    checked={v.contact_consent}
                    onChange={(e) => setVisitors((list) => list.map((x) => (x.key === v.key ? { ...x, contact_consent: e.target.checked } : x)))}
                  />
                )}
              </div>
            ))}
            <Button variant="secondary" block onClick={() => setVisitors((list) => [...list, { key: Date.now(), full_name: "", phone: "", contact_consent: false }])}>
              <Icon name="plus" size={18} />
              Visitante
            </Button>
          </section>

          <details className="mt-4 rounded-card bg-surface p-4 shadow-card">
            <summary className="cursor-pointer headline">Oferta e observações</summary>
            <div className="mt-4 space-y-4">
              <TextField label="Oferta (R$)" inputMode="decimal" placeholder="0,00" value={offering} onChange={(e) => setOffering(e.target.value.replace(/[^\d,.]/g, ""))} />
              <TextField label="Observações" value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={1000} hint="Ex.: tema do estudo, pedidos" />
            </div>
          </details>

          <div className="fixed inset-x-0 bottom-0 z-40 glass border-t border-separator/60 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
            <div className="mx-auto flex max-w-xl items-center gap-3">
              <p className="min-w-0 flex-1 headline tabular-nums" aria-live="polite">
                {count} {count === 1 ? "presente" : "presentes"}
              </p>
              <Button size="large" loading={busy} disabled={!heldOn || !visitorsOk} onClick={submit}>
                Enviar
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
