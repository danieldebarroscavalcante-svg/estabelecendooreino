"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { api, ApiError } from "@/lib/api";
import { currentPosition, time, type CheckinStatus, type ServiceItem } from "@/lib/services";

type State = "locating" | "inside" | "outside" | "denied" | "error" | "done" | "busy";

/**
 * One-tap check-in (F1-17). Shown only during the check-in window; the button appears only when
 * the phone is inside the temple radius. The position is sent to be compared and then discarded.
 */
export function CheckinCard() {
  const [status, setStatus] = useState<CheckinStatus | null>(null);
  const [state, setState] = useState<State>("locating");
  const [message, setMessage] = useState<string | null>(null);

  const service: ServiceItem | undefined = status?.services[0];

  const locate = useCallback(async (target: ServiceItem) => {
    setState("locating");
    try {
      const position = await currentPosition();
      const result = await api<{ inside: boolean }>(`/services/${target.id}/checkin`, { method: "POST", body: { ...position, confirm: false } });
      setState(result.inside ? "inside" : "outside");
    } catch (e) {
      if (e instanceof ApiError) {
        setMessage(e.message);
        setState("error");
      } else setState("denied");
    }
  }, []);

  useEffect(() => {
    let alive = true;
    api<CheckinStatus>("/services/checkin")
      .then((s) => {
        if (!alive) return;
        setStatus(s);
        const open = s.services[0];
        if (!open) return;
        if (open.checked_in) setState("done");
        else if (s.location_consent && s.temple_ready) locate(open);
      })
      .catch(() => alive && setStatus(null));
    return () => {
      alive = false;
    };
  }, [locate]);

  async function confirm() {
    if (!service) return;
    setState("busy");
    try {
      const position = await currentPosition();
      await api(`/services/${service.id}/checkin`, { method: "POST", body: { ...position, confirm: true } });
      setState("done");
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Não foi possível confirmar sua localização.");
      setState("error");
    }
  }

  if (!status || !service || !status.temple_ready) return null;

  return (
    <Card className="mt-4 reveal">
      <p className="caption uppercase tracking-wider text-accent-text font-semibold">Agora · {time(service.starts_at)}</p>
      <p className="title-2 mt-1">{service.name}</p>
      {!status.location_consent ? (
        <div className="mt-3">
          <p className="footnote text-text-secondary">Para registrar sua presença com um toque, ative o check-in por localização. Sua posição é usada só na hora e nunca é guardada.</p>
          <Link href="/app/eu/privacidade" className="mt-3 inline-flex min-h-[44px] items-center text-accent-text">
            Ativar em Privacidade e dados
          </Link>
        </div>
      ) : state === "done" ? (
        <p className="mt-3 flex items-center gap-2 text-success">
          <Icon name="check" /> Presença registrada. Bom culto!
        </p>
      ) : state === "inside" || state === "busy" ? (
        <Button size="large" block className="mt-4" loading={state === "busy"} onClick={confirm}>
          Fazer check-in
        </Button>
      ) : state === "locating" ? (
        <p className="footnote text-text-secondary mt-3">Conferindo se você está no templo…</p>
      ) : (
        <div className="mt-3">
          <p className="footnote text-text-secondary">
            {state === "outside"
              ? "O check-in aparece quando você chega ao templo."
              : state === "denied"
                ? "O celular não liberou a localização. Permita o acesso para este site nos ajustes do navegador, ou registre a presença na recepção."
                : message}
          </p>
          <Button variant="secondary" size="small" className="mt-3" onClick={() => locate(service)}>
            Tentar de novo
          </Button>
        </div>
      )}
    </Card>
  );
}
