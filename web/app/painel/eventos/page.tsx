"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { eventWhen, fromLocalInput, STATUS_LABEL, type EventSettings, type EventSummary } from "@/lib/events";

type List = { can_create: boolean; ministry_required: boolean; ministries: { id: string; name: string }[]; items: EventSummary[] };

/** Events the person reaches, with seats taken (F1-27). */
export default function EventosPage() {
  const [data, setData] = useState<List | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const load = useCallback(
    () =>
      api<List>("/events")
        .then(setData)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="title-large">Eventos</h1>
          <p className="text-text-secondary mt-1">Inscrições com QR Code, lista de espera e recepção na porta.</p>
        </div>
        {data?.can_create && (
          <Button onClick={() => setCreating(true)}>
            <Icon name="plus" size={18} />
            Novo evento
          </Button>
        )}
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!data ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : data.items.length === 0 ? (
        <p className="mt-8 text-text-secondary">Nenhum evento por aqui ainda.</p>
      ) : (
        <ul className="mt-6 grid gap-3 md:grid-cols-2">
          {data.items.map((e) => {
            const pct = Math.min(100, Math.round((e.registered / Math.max(1, e.registration_limit)) * 100));
            return (
              <li key={e.slug}>
                <Link href={`/painel/eventos/${e.slug}`} className="block rounded-card bg-surface p-5 shadow-card">
                  <div className="flex items-start justify-between gap-3">
                    <h2 className="title-3">{e.title}</h2>
                    <span className={cn("shrink-0 rounded-full px-2.5 py-1 footnote", e.status === "open" ? "bg-success/15 text-success" : "bg-fill")}>{STATUS_LABEL[e.status]}</span>
                  </div>
                  <p className="footnote text-text-secondary mt-1">
                    {eventWhen(e.starts_at)}
                    {e.ministry && ` · ${e.ministry}`}
                  </p>
                  <div className="mt-4 h-2 overflow-hidden rounded-full bg-fill" aria-hidden="true">
                    <div className="h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
                  </div>
                  <p className="footnote mt-2">
                    {e.registered} de {e.registration_limit} inscrições · {e.capacity} lugares
                  </p>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      {data && <CreateSheet data={data} open={creating} onClose={() => setCreating(false)} />}
    </>
  );
}

function CreateSheet({ data, open, onClose }: { data: List; open: boolean; onClose: () => void }) {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [capacity, setCapacity] = useState("120");
  const [ministryId, setMinistryId] = useState(data.ministry_required ? (data.ministries[0]?.id ?? "") : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const event = await api<EventSettings>("/events", {
        method: "POST",
        body: { title, starts_at: fromLocalInput(startsAt), capacity: Number(capacity), ministry_id: ministryId || null },
      });
      // Close the modal first: a dialog left open keeps the next page inert.
      onClose();
      router.push(`/painel/eventos/${event.slug}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Novo evento">
      <div className="space-y-4">
        <TextField label="Nome do evento" value={title} onChange={(e) => setTitle(e.target.value)} />
        <TextField label="Data e hora" type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} />
        <TextField label="Lugares" type="number" inputMode="numeric" min={1} value={capacity} onChange={(e) => setCapacity(e.target.value)} />
        <SelectField label="Ministério responsável" hint={data.ministry_required ? undefined : "Opcional"} value={ministryId} onChange={(e) => setMinistryId(e.target.value)}>
          {!data.ministry_required && <option value="">Nenhum (igreja)</option>}
          {data.ministries.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </SelectField>
        <p className="footnote text-text-secondary">O evento nasce como rascunho: só a equipe vê. Depois você ajusta cotas, local e abre as inscrições.</p>
        {error && <Notice tone="error" title={error} />}
        <Button block loading={busy} disabled={title.trim().length < 3 || !startsAt || Number(capacity) < 1} onClick={create}>
          Criar evento
        </Button>
      </div>
    </Sheet>
  );
}
