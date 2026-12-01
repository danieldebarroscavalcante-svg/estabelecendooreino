"use client";

import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { AGE_LABEL, eventWhen, type PublicOrder } from "@/lib/events";

/** "My tickets": the link from the e-mail. QR codes to show at the door and cancellation (ported from EVENTMER). */
export default function IngressoPage() {
  return (
    <Suspense>
      <Tickets />
    </Suspense>
  );
}

function Tickets() {
  const { token } = useParams<{ token: string }>();
  const fresh = useSearchParams().get("novo") === "1";
  const [order, setOrder] = useState<PublicOrder | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    () =>
      api<PublicOrder>(`/public/event-orders/${token}`)
        .then(setOrder)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [token],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function cancel(ticketIds: string[], question: string) {
    if (!window.confirm(question)) return;
    setBusy(true);
    setError(null);
    try {
      setOrder(await api<PublicOrder>(`/public/event-orders/${token}/cancel`, { method: "POST", body: { ticket_ids: ticketIds } }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível cancelar.");
    } finally {
      setBusy(false);
    }
  }

  if (!order) {
    return error ? (
      <Notice tone="error" title={error} />
    ) : (
      <div className="grid place-items-center py-16 text-text-secondary">
        <Spinner size={28} />
      </div>
    );
  }

  const valid = order.tickets.filter((t) => t.status === "valid");
  return (
    <>
      {fresh && order.status === "confirmed" && (
        <Notice tone="success" title="Inscrição confirmada!" className="mb-6">
          Enviamos os ingressos para {order.buyer_email}. Você também pode mostrar esta tela na entrada.
        </Notice>
      )}
      <header className="text-center">
        <h1 className="title-1">{order.event.title}</h1>
        <p className="headline mt-2">{eventWhen(order.event.starts_at)}</p>
        {order.event.venue_name && <p className="footnote text-text-secondary mt-1">{[order.event.venue_name, order.event.venue_address].filter(Boolean).join(" · ")}</p>}
        <p className="footnote text-text-secondary mt-3">
          Inscrição <span className="font-mono">{order.code}</span> · {order.buyer_name}
        </p>
      </header>
      {error && <Notice tone="error" title={error} className="mt-4" />}
      {order.status === "cancelled" && <Notice tone="info" title="Inscrição cancelada" className="mt-6">Obrigado por liberar a vaga para outra família.</Notice>}

      <ul className="mt-6 space-y-4">
        {order.tickets.map((t) => (
          <li key={t.id} className="rounded-card bg-surface p-5 text-center shadow-card">
            <p className="title-3">{t.attendee_name}</p>
            <p className="footnote text-text-secondary">
              {AGE_LABEL[t.age_group] ?? t.age_group}
              {t.priority && " · atendimento prioritário"}
            </p>
            {t.status === "valid" && t.qr_image ? (
              /* White behind the QR in both themes, so any reader can scan it. */
              <div className="mx-auto mt-4 w-fit rounded-control bg-white p-3">
                {/* eslint-disable-next-line @next/next/no-img-element -- inline SVG data from the API */}
                <img src={t.qr_image} alt={`QR Code de ${t.attendee_name}`} className="h-56 w-56" />
              </div>
            ) : (
              <p className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-fill px-3 py-1 footnote">
                {t.status === "used" ? <Icon name="check" size={16} /> : null}
                {t.status === "used" ? "Já entrou" : "Cancelado"}
              </p>
            )}
            {t.status === "valid" && valid.length > 1 && (
              <Button size="small" variant="plain" className="mt-2 text-danger" disabled={busy} onClick={() => cancel([t.id], `Cancelar o ingresso de ${t.attendee_name}?`)}>
                Cancelar só este ingresso
              </Button>
            )}
          </li>
        ))}
      </ul>

      {valid.length > 0 && (
        <div className="mt-8 text-center">
          <p className="footnote text-text-secondary">Não vai poder ir? Cancele para liberar a vaga: há famílias esperando.</p>
          <Button variant="secondary" className="mt-3 text-danger" disabled={busy} onClick={() => cancel([], "Cancelar a inscrição inteira?")}>
            Cancelar {valid.length > 1 ? "toda a inscrição" : "a inscrição"}
          </Button>
        </div>
      )}
    </>
  );
}
