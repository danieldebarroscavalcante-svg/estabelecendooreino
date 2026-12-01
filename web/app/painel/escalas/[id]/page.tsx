"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import {
  type ScheduleDetail,
  serviceWhen,
  STATUS_LABEL,
  SWAP_LABEL,
} from "@/lib/schedules";

type Slot = ScheduleDetail["slots"][number];
type Candidate = {
  id: string;
  name: string;
  available: boolean;
  reasons: string[];
};

/** One ministry's schedule for one service: who serves in each function (F1-25). */
export default function EscalaPage() {
  const { id } = useParams<{ id: string }>();
  const [schedule, setSchedule] = useState<ScheduleDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [picking, setPicking] = useState<Slot | null>(null);

  const load = useCallback(
    () =>
      api<ScheduleDetail>(`/schedules/${id}`)
        .then(setSchedule)
        .catch((e) =>
          setError(
            e instanceof ApiError ? e.message : "Não foi possível carregar.",
          ),
        ),
    [id],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function act<T>(promise: Promise<T>): Promise<T | null> {
    setError(null);
    setNotice(null);
    try {
      const result = await promise;
      await load();
      return result;
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Não foi possível concluir.",
      );
      return null;
    }
  }

  function setNeed(slot: Slot, quantity: number) {
    if (!schedule) return;
    const needs = schedule.slots.map((s) => ({
      function_id: s.function.id,
      quantity: s.function.id === slot.function.id ? quantity : s.needed,
    }));
    act(api(`/schedules/${id}`, { method: "PATCH", body: { needs } }));
  }

  async function publish() {
    const result = await act(
      api<{ notified: number }>(`/schedules/${id}/publish`, { method: "POST" }),
    );
    if (result)
      setNotice(
        result.notified
          ? `Escala publicada. ${result.notified} ${result.notified === 1 ? "pessoa avisada" : "pessoas avisadas"} por e-mail.`
          : "Escala publicada.",
      );
  }

  return (
    <>
      <Link
        href="/painel/escalas"
        className="inline-flex items-center gap-1 text-accent-text footnote"
      >
        <Icon name="back" size={16} />
        Escalas
      </Link>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {notice && <Notice tone="success" title={notice} className="mt-6" />}
      {!schedule ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="title-large">{schedule.ministry.name}</h1>
              <p className="text-text-secondary mt-1">
                {schedule.service.name} · {serviceWhen(schedule.service)}
              </p>
              <p className="footnote mt-2">
                <span
                  className={cn(
                    "rounded-full px-2.5 py-1",
                    schedule.status === "publicada"
                      ? "bg-success/15 text-success"
                      : "bg-fill",
                  )}
                >
                  {schedule.status === "publicada" ? "Publicada" : "Rascunho"}
                </span>
                <span className="ml-3 text-text-secondary">
                  {schedule.filled} escalados · {schedule.confirmed} confirmados
                  {schedule.declined > 0 && ` · ${schedule.declined} recusaram`}
                </span>
              </p>
            </div>
            {/* After publishing, whoever is added is told at once: no second button needed. */}
            {schedule.can_edit && schedule.status === "rascunho" && (
              <Button onClick={publish} disabled={schedule.filled === 0}>
                Publicar e avisar
              </Button>
            )}
          </div>
          {schedule.status === "rascunho" && schedule.can_edit && (
            <p className="footnote text-text-secondary mt-3">
              Enquanto for rascunho, ninguém vê nem recebe aviso. Ao publicar,
              cada pessoa recebe um e-mail e responde pelo app.
            </p>
          )}

          <div className="mt-6 space-y-4">
            {schedule.slots.map((slot) => {
              const active = slot.assignments.filter(
                (a) => a.status === "pendente" || a.status === "confirmado",
              );
              const missing = Math.max(0, slot.needed - active.length);
              return (
                <section
                  key={slot.function.id}
                  className="rounded-card bg-surface p-4 shadow-card"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="headline">
                      {slot.function.name}
                      <span
                        className={cn(
                          "ml-2 footnote font-normal",
                          missing ? "text-warning" : "text-text-secondary",
                        )}
                      >
                        {active.length}/{slot.needed}
                        {missing > 0 && ` · faltam ${missing}`}
                      </span>
                    </h2>
                    {schedule.can_edit && (
                      <span className="flex items-center gap-2">
                        <span className="footnote text-text-secondary">
                          Precisa de
                        </span>
                        <Button
                          size="small"
                          variant="secondary"
                          aria-label={`Menos ${slot.function.name}`}
                          disabled={slot.needed === 0}
                          onClick={() => setNeed(slot, slot.needed - 1)}
                        >
                          −
                        </Button>
                        <span className="w-6 text-center">{slot.needed}</span>
                        <Button
                          size="small"
                          variant="secondary"
                          aria-label={`Mais ${slot.function.name}`}
                          onClick={() => setNeed(slot, slot.needed + 1)}
                        >
                          +
                        </Button>
                      </span>
                    )}
                  </div>
                  <ul className="mt-2 divide-y divide-separator/70">
                    {slot.assignments.map((a) => (
                      <li
                        key={a.id}
                        className="flex min-h-[48px] flex-wrap items-center justify-between gap-3 py-2"
                      >
                        <span
                          className={cn(
                            a.status === "trocado" || a.status === "recusado"
                              ? "text-text-secondary line-through"
                              : undefined,
                          )}
                        >
                          {a.person.name}
                          <span className="block footnote text-text-secondary no-underline">
                            {STATUS_LABEL[a.status]}
                            {a.decline_reason && `: ${a.decline_reason}`}
                            {a.swap &&
                              ` · ${SWAP_LABEL[a.swap.status]} (${a.swap.colleague.name})`}
                          </span>
                        </span>
                        {schedule.can_edit &&
                          (a.status === "pendente" ||
                            a.status === "confirmado") && (
                            <Button
                              size="small"
                              variant="plain"
                              className="text-danger"
                              onClick={() =>
                                window.confirm(
                                  `Tirar ${a.person.name} da escala?`,
                                ) &&
                                act(
                                  api(`/schedules/${id}/assignments/${a.id}`, {
                                    method: "DELETE",
                                  }),
                                )
                              }
                            >
                              Tirar
                            </Button>
                          )}
                      </li>
                    ))}
                  </ul>
                  {schedule.can_edit && (
                    <Button
                      size="small"
                      variant="plain"
                      className="mt-1"
                      onClick={() => setPicking(slot)}
                    >
                      <Icon name="plus" size={16} />
                      Escalar
                    </Button>
                  )}
                </section>
              );
            })}
            {schedule.slots.length === 0 && (
              <p className="text-text-secondary">
                Este ministério ainda não tem funções. Cadastre em Ministérios.
              </p>
            )}
          </div>
          <PickSheet
            key={picking?.function.id ?? "none"}
            scheduleId={id}
            slot={picking}
            onClose={() => setPicking(null)}
            act={act}
          />
        </>
      )}
    </>
  );
}

function PickSheet({
  scheduleId,
  slot,
  onClose,
  act,
}: {
  scheduleId: string;
  slot: Slot | null;
  onClose: () => void;
  act: <T>(p: Promise<T>) => Promise<T | null>;
}) {
  const [candidates, setCandidates] = useState<Candidate[] | null>(null);
  useEffect(() => {
    if (!slot) return;
    api<Candidate[]>(
      `/schedules/${scheduleId}/candidates?function_id=${slot.function.id}`,
    )
      .then(setCandidates)
      .catch(() => setCandidates([]));
  }, [slot, scheduleId]);

  return (
    <Sheet
      open={slot !== null}
      onClose={onClose}
      title={slot ? `Escalar · ${slot.function.name}` : "Escalar"}
    >
      {!candidates ? (
        <div className="grid place-items-center py-8 text-text-secondary">
          <Spinner />
        </div>
      ) : candidates.length === 0 ? (
        <p className="text-text-secondary">
          Ninguém no ministério tem essa função ligada. Ligue a função na
          pessoa, em Ministérios.
        </p>
      ) : (
        <ul className="divide-y divide-separator/70">
          {candidates.map((c) => (
            <li
              key={c.id}
              className="flex min-h-[52px] items-center justify-between gap-3 py-2"
            >
              <span className={c.available ? undefined : "text-text-secondary"}>
                {c.name}
                {c.reasons.map((r) => (
                  <span key={r} className="block footnote">
                    {r}
                  </span>
                ))}
              </span>
              {c.available && (
                <Button
                  size="small"
                  onClick={async () =>
                    (await act(
                      api(`/schedules/${scheduleId}/assignments`, {
                        method: "POST",
                        body: {
                          person_id: c.id,
                          function_id: slot!.function.id,
                        },
                      }),
                    )) && onClose()
                  }
                >
                  Escalar
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Sheet>
  );
}
