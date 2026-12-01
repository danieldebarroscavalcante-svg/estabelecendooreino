"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { type Board, type ScheduleDetail, serviceWhen } from "@/lib/schedules";

type Swap = {
  id: string;
  schedule_id: string;
  label: string;
  from: { name: string };
  to: { name: string };
};
type TemplateRow = {
  service_template: {
    id: string;
    name: string;
    weekday_label: string;
    start_time: string;
  };
  needs: { function: { id: string; name: string }; quantity: number }[];
};

/** Next weeks of services and how the schedule of each ministry is going (F1-25). */
export default function EscalasPage() {
  const router = useRouter();
  const [ministryId, setMinistryId] = useState<string | null>(null);
  const [board, setBoard] = useState<Board | null>(null);
  const [swaps, setSwaps] = useState<Swap[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    const query = ministryId ? `?ministry_id=${ministryId}` : "";
    return api<Board>(`/schedules/board${query}`)
      .then((b) => {
        setBoard(b);
        if (b.can_edit)
          api<Swap[]>("/schedules/swaps")
            .then(setSwaps)
            .catch(() => setSwaps([]));
        else setSwaps([]);
      })
      .catch((e) =>
        setError(
          e instanceof ApiError ? e.message : "Não foi possível carregar.",
        ),
      );
  }, [ministryId]);
  useEffect(() => {
    load();
  }, [load]);

  async function call(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await load();
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Não foi possível concluir.",
      );
    }
  }

  async function build(serviceId: string) {
    if (!board?.ministry) return;
    setBusy(serviceId);
    setError(null);
    try {
      const created = await api<ScheduleDetail>("/schedules", {
        method: "POST",
        body: {
          ministry_id: board.ministry.id,
          service_id: serviceId,
          copy_previous: true,
        },
      });
      router.push(`/painel/escalas/${created.id}`);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Não foi possível montar a escala.",
      );
      setBusy(null);
    }
  }

  return (
    <>
      <h1 className="title-large">Escalas</h1>
      <p className="text-text-secondary mt-1">
        Monte a escala de cada culto, publique e acompanhe quem confirmou.
      </p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!board ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : !board.ministry ? (
        <p className="mt-6 text-text-secondary">
          Nenhum ministério no seu alcance.
        </p>
      ) : (
        <>
          {board.ministries.length > 1 && (
            <SelectField
              label="Ministério"
              surface="canvas"
              value={board.ministry.id}
              onChange={(e) => setMinistryId(e.target.value)}
              className="mt-6 max-w-sm"
            >
              {board.ministries.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </SelectField>
          )}

          {swaps.length > 0 && (
            <section className="mt-6 rounded-card bg-surface p-5 shadow-card">
              <h2 className="title-3">Trocas para aprovar</h2>
              <ul className="mt-2 divide-y divide-separator/70">
                {swaps.map((s) => (
                  <li
                    key={s.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <span>
                      <span className="font-medium">
                        {s.from.name} → {s.to.name}
                      </span>
                      <span className="block footnote text-text-secondary">
                        {s.label}
                      </span>
                    </span>
                    <span className="flex gap-2">
                      <Button
                        size="small"
                        onClick={() =>
                          call(
                            api(`/schedules/swaps/${s.id}/decision`, {
                              method: "POST",
                              body: { approve: true },
                            }),
                          )
                        }
                      >
                        Aprovar
                      </Button>
                      <Button
                        size="small"
                        variant="secondary"
                        onClick={() =>
                          call(
                            api(`/schedules/swaps/${s.id}/decision`, {
                              method: "POST",
                              body: { approve: false },
                            }),
                          )
                        }
                      >
                        Recusar
                      </Button>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="mt-6">
            <h2 className="title-2 mb-3">
              Próximos cultos · {board.ministry.name}
            </h2>
            <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
              {board.services.map((s) => {
                const sc = s.schedule;
                return (
                  <li
                    key={s.id}
                    className="flex min-h-[64px] flex-wrap items-center justify-between gap-3 px-4 py-3"
                  >
                    <span className="min-w-0">
                      <span className="block font-medium">
                        {serviceWhen(s)}
                      </span>
                      <span className="block footnote text-text-secondary">
                        {s.name}
                      </span>
                    </span>
                    {sc ? (
                      <Link
                        href={`/painel/escalas/${sc.id}`}
                        className="flex items-center gap-3"
                      >
                        <span
                          className={cn(
                            "rounded-full px-2.5 py-1 footnote",
                            sc.status === "publicada"
                              ? "bg-success/15 text-success"
                              : "bg-fill",
                          )}
                        >
                          {sc.status === "publicada" ? "Publicada" : "Rascunho"}
                        </span>
                        <span className="footnote text-text-secondary">
                          {sc.filled}/{sc.needed || sc.filled} escalados ·{" "}
                          {sc.confirmed} confirmados
                          {sc.declined > 0 && (
                            <span className="text-danger">
                              {" "}
                              · {sc.declined} recusaram
                            </span>
                          )}
                        </span>
                        <Icon
                          name="chevron"
                          size={16}
                          className="text-text-secondary"
                        />
                      </Link>
                    ) : board.can_edit ? (
                      <Button
                        size="small"
                        variant="secondary"
                        loading={busy === s.id}
                        onClick={() => build(s.id)}
                      >
                        Montar escala
                      </Button>
                    ) : (
                      <span className="footnote text-text-secondary">
                        Sem escala
                      </span>
                    )}
                  </li>
                );
              })}
              {board.services.length === 0 && (
                <li className="px-4 py-8 text-center text-text-secondary">
                  Nenhum culto nas próximas semanas.
                </li>
              )}
            </ul>
            {board.can_edit && (
              <p className="footnote text-text-secondary mt-2 px-1">
                “Montar escala” já traz quantas pessoas cada função precisa e
                repete a equipe do mesmo culto na semana anterior, se ela
                estiver livre.
              </p>
            )}
          </section>

          {board.can_edit && <Templates key={board.ministry.id} ministryId={board.ministry.id} />}
        </>
      )}
    </>
  );
}

function Templates({ ministryId }: { ministryId: string }) {
  const [rows, setRows] = useState<TemplateRow[] | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<TemplateRow[]>(`/schedules/templates?ministry_id=${ministryId}`)
      .then(setRows)
      .catch(() => setRows([]));
  }, [ministryId]);

  function change(templateId: string, functionId: string, quantity: number) {
    setRows((current) =>
      (current ?? []).map((r) =>
        r.service_template.id === templateId
          ? {
              ...r,
              needs: r.needs.map((n) =>
                n.function.id === functionId ? { ...n, quantity } : n,
              ),
            }
          : r,
      ),
    );
  }

  async function save(row: TemplateRow) {
    setError(null);
    setSaved(null);
    try {
      await api("/schedules/templates", {
        method: "PUT",
        body: {
          ministry_id: ministryId,
          service_template_id: row.service_template.id,
          needs: row.needs.map((n) => ({
            function_id: n.function.id,
            quantity: n.quantity,
          })),
        },
      });
      setSaved(row.service_template.id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    }
  }

  if (!rows || rows.length === 0 || rows[0].needs.length === 0) return null;
  return (
    <section className="mt-10">
      <h2 className="title-2">Modelo por culto</h2>
      <p className="footnote text-text-secondary mt-1">
        Quantas pessoas de cada função este ministério precisa em cada culto
        fixo. Vale para as próximas escalas montadas.
      </p>
      {error && <Notice tone="error" title={error} className="mt-3" />}
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        {rows.map((row) => (
          <div
            key={row.service_template.id}
            className="rounded-card bg-surface p-4 shadow-card"
          >
            <p className="headline">
              {row.service_template.name}
              <span className="block footnote font-normal text-text-secondary">
                {row.service_template.weekday_label},{" "}
                {row.service_template.start_time.slice(0, 5).replace(":00", "h").replace(":", "h")}
              </span>
            </p>
            <ul className="mt-2 space-y-2">
              {row.needs.map((n) => (
                <li
                  key={n.function.id}
                  className="flex items-center justify-between gap-3"
                >
                  <span>{n.function.name}</span>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    inputMode="numeric"
                    aria-label={`${n.function.name} em ${row.service_template.name}`}
                    value={n.quantity}
                    onChange={(e) =>
                      change(
                        row.service_template.id,
                        n.function.id,
                        Math.max(0, Math.min(50, Number(e.target.value) || 0)),
                      )
                    }
                    className="h-11 w-20 rounded-control bg-surface-raised px-3 text-center"
                  />
                </li>
              ))}
            </ul>
            <div className="mt-3 flex items-center gap-3">
              <Button
                size="small"
                variant="secondary"
                onClick={() => save(row)}
              >
                Salvar
              </Button>
              {saved === row.service_template.id && (
                <span className="footnote text-success">Salvo</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
