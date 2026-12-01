"use client";

import { useParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { ReferenceLinks } from "@/components/content/home-cards";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { PlanDay, PlanSummary } from "@/lib/content";

type Detail = PlanSummary & { days: PlanDay[] };

/** A reading plan: the days, what to read each one and the progress (F1-38). */
export default function PlanoPage() {
  return (
    <Suspense>
      <Plan />
    </Suspense>
  );
}

function Plan() {
  const { id } = useParams<{ id: string }>();
  const [plan, setPlan] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Detail>(`/content/plans/${id}`)
        .then(setPlan)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [id],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function act(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  return (
    <>
      <NavBar title="Plano de leitura" back={{ href: "/app/conteudo", label: "Conteúdo" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!plan ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <>
            <h1 className="title-1 mt-4">{plan.title}</h1>
            {plan.description && <p className="text-text-secondary mt-1">{plan.description}</p>}
            {!plan.enrolled ? (
              <Button size="large" block className="mt-6" onClick={() => act(api(`/me/plans/${id}/start`, { method: "POST" }))}>
                Começar este plano
              </Button>
            ) : (
              <p className="mt-3 text-text-secondary">
                {plan.finished ? "Plano concluído 🎉" : `${plan.done} de ${plan.total_days} dias lidos`}
              </p>
            )}
            <ul className="mt-6 space-y-3">
              {plan.days.map((d) => {
                const current = plan.enrolled && d.day === plan.next_day;
                return (
                  <li key={d.day} className={cn("rounded-card bg-surface p-4 shadow-card", current && "ring-2 ring-accent")}>
                    <div className="flex items-center justify-between gap-3">
                      <p className={cn("headline", d.done && "text-text-secondary")}>
                        Dia {d.day}
                        {current && <span className="ml-2 footnote font-normal text-accent-text">hoje</span>}
                      </p>
                      {plan.enrolled && (
                        <button
                          type="button"
                          aria-pressed={d.done}
                          aria-label={d.done ? `Desmarcar o dia ${d.day}` : `Marcar o dia ${d.day} como lido`}
                          onClick={() => act(api(`/me/plans/${id}/days/${d.day}`, { method: "POST", body: { read: !d.done } }))}
                          className={cn("grid h-10 w-10 place-items-center rounded-full", d.done ? "bg-success text-white" : "bg-fill text-text-secondary")}
                        >
                          <Icon name="check" size={20} />
                        </button>
                      )}
                    </div>
                    <div className="mt-2">
                      <ReferenceLinks references={d.references} />
                    </div>
                  </li>
                );
              })}
            </ul>
            {plan.enrolled && (
              <Button
                variant="plain"
                className="mt-6 text-danger"
                onClick={() => window.confirm("Sair deste plano? Seu progresso nele será apagado.") && act(api(`/me/plans/${id}`, { method: "DELETE" }))}
              >
                Sair do plano
              </Button>
            )}
          </>
        )}
      </main>
    </>
  );
}
