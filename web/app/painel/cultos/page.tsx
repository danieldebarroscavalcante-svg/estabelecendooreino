"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError } from "@/lib/api";
import { dayLabel, groupByDay, time, WEEKDAYS, type ServiceItem, type Template } from "@/lib/services";

type Tab = "proximos" | "fixos" | "templo";

export default function CultosPage() {
  const [tab, setTab] = useState<Tab>("proximos");
  return (
    <>
      <h1 className="title-large">Cultos</h1>
      <p className="text-text-secondary mt-1">Agenda das próximas semanas, cultos fixos e o ponto do templo para o check-in.</p>
      <div className="mt-6 max-w-md">
        <Segmented<Tab>
          label="Seções de cultos"
          value={tab}
          onChange={setTab}
          options={[
            { value: "proximos", label: "Próximos" },
            { value: "fixos", label: "Cultos fixos" },
            { value: "templo", label: "Templo" },
          ]}
        />
      </div>
      <div className="mt-8">
        {tab === "proximos" && <Upcoming />}
        {tab === "fixos" && <Templates />}
        {tab === "templo" && <Temple />}
      </div>
    </>
  );
}

function Upcoming() {
  const [items, setItems] = useState<ServiceItem[] | null>(null);
  const [editing, setEditing] = useState<ServiceItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<ServiceItem[]>("/services?days=56")
        .then(setItems)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function patch(service: ServiceItem, body: Record<string, unknown>) {
    setError(null);
    try {
      await api(`/services/${service.id}`, { method: "PATCH", body });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    }
  }

  if (!items) return error ? <Notice tone="error" title={error} /> : <Spinner size={24} />;
  return (
    <div className="space-y-6">
      {error && <Notice tone="error" title={error} />}
      {groupByDay(items).map(([key, services]) => (
        <section key={key}>
          <h2 className="footnote uppercase tracking-[0.02em] text-text-secondary px-1 mb-2">{dayLabel(services[0].starts_at)}</h2>
          <div className="overflow-x-auto rounded-card bg-surface shadow-card">
            <table className="w-full text-left">
              <tbody>
                {services.map((s) => (
                  <tr key={s.id} className="border-t border-separator/70 first:border-t-0">
                    <td className="px-4 py-3 w-20 tabular-nums">{time(s.starts_at)}</td>
                    <td className="px-4 py-3">
                      {s.takes_attendance ? (
                        <Link href={`/painel/cultos/${s.id}`} className={`font-medium hover:underline underline-offset-4 ${s.status === "cancelado" ? "line-through text-text-secondary" : ""}`}>
                          {s.name}
                        </Link>
                      ) : (
                        <span className={s.status === "cancelado" ? "line-through text-text-secondary" : undefined}>{s.name}</span>
                      )}
                      <span className="block footnote text-text-secondary">
                        {s.status === "cancelado"
                          ? "Cancelado"
                          : s.takes_attendance
                            ? `${s.attendance_count ?? 0} check-ins${s.headcount ? ` · público ${s.headcount.adults + s.headcount.children}` : ""}`
                            : "Sem presença"}
                        {s.youtube_url && " · YouTube"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <Button size="small" variant="plain" onClick={() => setEditing(s)}>
                        Editar
                      </Button>
                      <Button size="small" variant="plain" className={s.status === "cancelado" ? undefined : "text-danger"} onClick={() => patch(s, { status: s.status === "cancelado" ? "agendado" : "cancelado" })}>
                        {s.status === "cancelado" ? "Reativar" : "Cancelar"}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
      <EditSheet service={editing} onClose={() => setEditing(null)} onSave={async (body) => editing && (await patch(editing, body))} />
    </div>
  );
}

function toLocalInput(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function EditSheet({ service, onClose, onSave }: { service: ServiceItem | null; onClose: () => void; onSave: (body: Record<string, unknown>) => Promise<unknown> }) {
  return (
    <Sheet open={!!service} onClose={onClose} title={service ? `${service.name} · ${dayLabel(service.starts_at)}` : "Editar"}>
      {service && <EditForm key={service.id} service={service} onClose={onClose} onSave={onSave} />}
    </Sheet>
  );
}

function EditForm({ service, onClose, onSave }: { service: ServiceItem; onClose: () => void; onSave: (body: Record<string, unknown>) => Promise<unknown> }) {
  const [startsAt, setStartsAt] = useState(toLocalInput(service.starts_at));
  const [youtube, setYoutube] = useState(service.youtube_url ?? "");
  const [notes, setNotes] = useState(service.notes ?? "");
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    const body: Record<string, unknown> = { youtube_url: youtube || null, notes: notes || null };
    if (startsAt !== toLocalInput(service.starts_at)) body.starts_at = new Date(startsAt).toISOString();
    await onSave(body);
    setBusy(false);
    onClose();
  }

  return (
    <div className="space-y-5">
      <TextField label="Data e horário" type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} hint="Mude só esta data; o culto fixo continua igual." />
      <TextField label="Link do YouTube" type="url" placeholder="https://www.youtube.com/live/…" value={youtube} onChange={(e) => setYoutube(e.target.value)} />
      <TextField label="Aviso na agenda" placeholder="Ex.: Santa Ceia" value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={500} />
      <Button block loading={busy} onClick={save}>
        Salvar
      </Button>
    </div>
  );
}

function Templates() {
  const [items, setItems] = useState<Template[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Template[]>("/services/templates")
        .then(setItems)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function patch(t: Template, body: Record<string, unknown>) {
    setError(null);
    try {
      await api(`/services/templates/${t.id}`, { method: "PATCH", body });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    }
  }

  if (!items) return error ? <Notice tone="error" title={error} /> : <Spinner size={24} />;
  return (
    <div className="space-y-4">
      {error && <Notice tone="error" title={error} />}
      <div className="overflow-x-auto rounded-card bg-surface shadow-card">
        <table className="w-full text-left">
          <thead className="footnote text-text-secondary">
            <tr>
              <th className="px-4 py-3 font-medium">Culto</th>
              <th className="px-4 py-3 font-medium">Dia e horário</th>
              <th className="px-4 py-3 font-medium">Presença</th>
              <th className="px-4 py-3 font-medium">Ativo</th>
            </tr>
          </thead>
          <tbody>
            {items.map((t) => (
              <tr key={t.id} className="border-t border-separator/70">
                <td className="px-4 py-3">{t.name}</td>
                <td className="px-4 py-3 text-text-secondary">
                  {WEEKDAYS[t.weekday]}, {t.start_time.slice(0, 5).replace(":", "h")} · {t.duration_min} min
                </td>
                <td className="px-4 py-3">
                  <Toggle label={`${t.name}: registra presença`} checked={t.takes_attendance} onChange={(v) => patch(t, { takes_attendance: v })} />
                </td>
                <td className="px-4 py-3">
                  <Toggle label={`${t.name}: ativo`} checked={t.is_active} onChange={(v) => patch(t, { is_active: v })} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote text-text-secondary px-1">Cada culto fixo gera as datas das próximas 8 semanas. Mudanças valem para as datas que ainda vão ser geradas; uma data específica se edita em Próximos.</p>
      <Button variant="secondary" onClick={() => setAdding(true)}>
        Novo culto fixo
      </Button>
      <NewTemplateSheet open={adding} onClose={() => setAdding(false)} onDone={load} />
    </div>
  );
}

function NewTemplateSheet({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [weekday, setWeekday] = useState("6");
  const [start, setStart] = useState("19:30");
  const [duration, setDuration] = useState("90");
  const [attendance, setAttendance] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await api("/services/templates", { method: "POST", body: { name, weekday: Number(weekday), start_time: start, duration_min: Number(duration), takes_attendance: attendance } });
      await onDone();
      setName("");
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Novo culto fixo">
      <div className="space-y-5">
        <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex.: Culto de oração" />
        <div className="grid grid-cols-2 gap-3">
          <SelectField label="Dia" value={weekday} onChange={(e) => setWeekday(e.target.value)}>
            {WEEKDAYS.map((d, i) => (
              <option key={d} value={i}>
                {d}
              </option>
            ))}
          </SelectField>
          <TextField label="Horário" type="time" value={start} onChange={(e) => setStart(e.target.value)} />
        </div>
        <TextField label="Duração (minutos)" type="number" inputMode="numeric" value={duration} onChange={(e) => setDuration(e.target.value)} />
        <CheckField label="Registra presença" hint="Desmarque para momentos como o café" checked={attendance} onChange={(e) => setAttendance(e.target.checked)} />
        {error && <Notice tone="error" title={error} />}
        <Button block loading={busy} disabled={name.trim().length < 2} onClick={submit}>
          Criar
        </Button>
      </div>
    </Sheet>
  );
}

function Temple() {
  const [location, setLocation] = useState<{ latitude: number | null; longitude: number | null; radius_m: number } | null>(null);
  const [radius, setRadius] = useState("80");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    api<{ latitude: number | null; longitude: number | null; radius_m: number }>("/services/location").then((l) => {
      setLocation(l);
      setRadius(String(l.radius_m));
    });
  }, []);

  async function pin() {
    setBusy(true);
    setMessage(null);
    navigator.geolocation.getCurrentPosition(
      async (p) => {
        try {
          setLocation(await api("/services/location", { method: "PUT", body: { latitude: p.coords.latitude, longitude: p.coords.longitude, radius_m: Number(radius) } }));
          setMessage({ tone: "success", text: `Templo marcado (precisão do celular: ${Math.round(p.coords.accuracy)} m).` });
        } catch (e) {
          setMessage({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível salvar." });
        } finally {
          setBusy(false);
        }
      },
      () => {
        setMessage({ tone: "error", text: "O navegador não liberou a localização." });
        setBusy(false);
      },
      { enableHighAccuracy: true, timeout: 20_000, maximumAge: 0 },
    );
  }

  if (!location) return <Spinner size={24} />;
  return (
    <div className="max-w-md space-y-5">
      <div className="rounded-card bg-surface p-5 shadow-card">
        <p className="headline">{location.latitude === null ? "O templo ainda não foi marcado" : "Templo marcado"}</p>
        <p className="footnote text-text-secondary mt-1">
          {location.latitude === null
            ? "Sem o ponto do templo, o check-in em um toque não aparece para os membros."
            : `${location.latitude.toFixed(5)}, ${location.longitude?.toFixed(5)} · raio de ${location.radius_m} m`}
        </p>
        <p className="footnote text-text-secondary mt-3">
          Para marcar, abra esta tela no celular <strong>dentro do templo</strong>, de preferência no meio do salão, e toque no botão. Esta é a posição do prédio, não de uma pessoa.
        </p>
      </div>
      <TextField label="Raio do check-in (metros)" surface="canvas" type="number" inputMode="numeric" value={radius} onChange={(e) => setRadius(e.target.value)} hint="Padrão 80 m. Aumente se o terreno for grande." />
      {message && <Notice tone={message.tone} title={message.text} />}
      <Button block loading={busy} onClick={pin}>
        Marcar o templo aqui
      </Button>
    </div>
  );
}
