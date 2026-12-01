"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { deltaText, type CellRow, type Health, type PersonRow, type Step } from "@/lib/insights";

type Weeks = "4" | "12";
type Drill = { title: string; path: string; kind: "people" | "cells" };

const CELL_LABELS: Record<string, string> = { ativa: "Ativas", multiplicando: "Multiplicando", pausada: "Pausadas" };

/** Health of the church at a glance (F1-40): each number opens the people behind it. */
export function HealthDashboard() {
  const [data, setData] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [weeks, setWeeks] = useState<Weeks>("12");
  const [drill, setDrill] = useState<Drill | null>(null);

  useEffect(() => {
    api<Health>("/insights/health")
      .then(setData)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar o painel de saúde."));
  }, []);

  if (error) return <Notice tone="error" title={error} className="mt-6" />;
  if (!data)
    return (
      <div className="grid place-items-center py-12 text-text-secondary">
        <Spinner />
      </div>
    );

  const open = !data.aggregate_only;
  const members = data.members[`new_${weeks}w`] as { value: number; delta: number | null };
  const att = data.attendance[`${weeks}w`];
  const ret = data.retention[`${weeks}w`];
  const steps = (data.journey?.[weeks === "4" ? "4w" : "12w"] as Step[] | undefined) ?? [];

  return (
    <section aria-labelledby="saude" className="mt-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="saude" className="title-2">
          Saúde da igreja
        </h2>
        <Segmented<Weeks>
          label="Período"
          value={weeks}
          onChange={setWeeks}
          options={[
            { value: "4", label: "4 semanas" },
            { value: "12", label: "12 semanas" },
          ]}
        />
      </div>
      {data.aggregate_only && <p className="footnote text-text-secondary mt-2">Seu acesso mostra os totais da igreja, sem os nomes das pessoas.</p>}
      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Stat
          label="Membros ativos"
          value={String(data.members.active)}
          hint={`${members.value} ${members.value === 1 ? "novo" : "novos"} no período · ${deltaText(members.delta)}`}
          onOpen={open ? () => setDrill({ title: "Membros ativos", path: "/insights/health/people?kind=members", kind: "people" }) : undefined}
        />
        <Stat
          label="Frequência média"
          value={att.average === null ? "—" : att.average.toLocaleString("pt-BR")}
          hint={att.services === 0 ? "Nenhum culto com presença no período" : `por culto, em ${att.services} ${att.services === 1 ? "culto" : "cultos"} · ${deltaText(att.delta)}`}
          onOpen={open ? () => setDrill({ title: "Quem esteve nos cultos", path: `/insights/health/people?kind=attendance&weeks=${weeks}`, kind: "people" }) : undefined}
        />
        <Stat
          label="Visitantes que voltaram em 90 dias"
          value={ret.rate === null ? "—" : `${ret.rate.toLocaleString("pt-BR")}%`}
          hint={ret.visitors === 0 ? "Ainda não há visitantes desse período para medir" : `${ret.returned} de ${ret.visitors} · ${deltaText(ret.delta, " pt")}`}
          onOpen={
            open && ret.visitors > 0
              ? () => setDrill({ title: "Visitantes que não voltaram", path: `/insights/health/people?kind=lost&weeks=${weeks}`, kind: "people" })
              : undefined
          }
          openLabel="Ver quem não voltou"
        />
      </div>

      <h3 className="headline mt-8">Células (MER HOME)</h3>
      <div className="mt-3 grid gap-4 sm:grid-cols-3">
        {(["ativa", "multiplicando", "pausada"] as const).map((status) => (
          <Stat
            key={status}
            label={CELL_LABELS[status]}
            value={String(data.cells[status])}
            onOpen={open && data.cells[status] > 0 ? () => setDrill({ title: `Células: ${CELL_LABELS[status].toLowerCase()}`, path: `/insights/health/cells?status=${status}`, kind: "cells" }) : undefined}
          />
        ))}
      </div>

      {data.journey && (
        <>
          <h3 className="headline mt-8">Jornada: {data.journey.track}</h3>
          <p className="footnote text-text-secondary mt-1">De quem entrou na jornada no período, quantos já concluíram cada etapa.</p>
          <ul className="mt-3 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
            {steps.map((s) => (
              <li key={s.id} className="px-4 py-3">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="font-medium">{s.name}</span>
                  <span className="shrink-0 text-text-secondary">{s.rate === null ? "—" : `${s.rate.toLocaleString("pt-BR")}%`}</span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-fill" aria-hidden="true">
                  <div className="h-full rounded-full bg-accent" style={{ width: `${s.rate ?? 0}%` }} />
                </div>
                <div className="mt-1 flex items-center justify-between gap-3 footnote text-text-secondary">
                  <span>
                    {s.done} de {s.enrolled}
                  </span>
                  {open && s.enrolled > 0 && (
                    <button
                      type="button"
                      className="text-accent-text"
                      onClick={() => setDrill({ title: `Faltam: ${s.name}`, path: `/insights/health/people?kind=step_pending&step_id=${s.id}`, kind: "people" })}
                    >
                      Ver quem falta
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
      <DrillSheet drill={drill} onClose={() => setDrill(null)} />
    </section>
  );
}

function Stat({ label, value, hint, onOpen, openLabel }: { label: string; value: string; hint?: string; onOpen?: () => void; openLabel?: string }) {
  const body = (
    <>
      <p className="footnote text-text-secondary">{label}</p>
      <p className="title-large mt-1">{value}</p>
      {hint && <p className="footnote text-text-secondary mt-1">{hint}</p>}
    </>
  );
  if (!onOpen) return <div className="rounded-card bg-surface p-5 shadow-card">{body}</div>;
  return (
    <button type="button" onClick={onOpen} aria-label={`${label}: ${value}. ${openLabel ?? "Ver as pessoas"}`} className={cn("rounded-card bg-surface p-5 text-left shadow-card transition-transform duration-200 ease-apple hover:-translate-y-0.5")}>
      {body}
      <p className="footnote mt-2 flex items-center gap-1 text-accent-text">
        {openLabel ?? "Ver lista"}
        <Icon name="chevron" size={14} />
      </p>
    </button>
  );
}

function DrillSheet({ drill, onClose }: { drill: Drill | null; onClose: () => void }) {
  return (
    <Sheet open={drill !== null} onClose={onClose} title={drill?.title ?? ""}>
      {drill && <DrillList key={drill.path} drill={drill} />}
    </Sheet>
  );
}

function DrillList({ drill }: { drill: Drill }) {
  const [rows, setRows] = useState<(PersonRow | CellRow)[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<{ people?: PersonRow[]; cells?: CellRow[] }>(drill.path)
      .then((res) => setRows(drill.kind === "cells" ? (res.cells ?? []) : (res.people ?? [])))
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar a lista."));
  }, [drill]);
  const kind = drill.kind;

  return (
    <>
      {error && <Notice tone="error" title={error} />}
      {!error && !rows && (
        <div className="grid place-items-center py-8 text-text-secondary">
          <Spinner />
        </div>
      )}
      {rows && rows.length === 0 && <p className="text-text-secondary">Ninguém por aqui.</p>}
      {rows && rows.length > 0 && (
        <ul className="divide-y divide-separator/70">
          {rows.map((r) => (
            <li key={r.id}>
              <Link href={kind === "cells" ? `/painel/mer-home/${r.id}` : `/painel/pessoas/${r.id}`} className="block py-3">
                <span className="block font-medium">{r.name}</span>
                <span className="block footnote text-text-secondary">{kind === "cells" ? (r as CellRow).meeting : (r as PersonRow).status}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
