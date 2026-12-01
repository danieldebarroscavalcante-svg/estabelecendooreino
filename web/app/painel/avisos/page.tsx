"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, TextArea, TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

type Option = { id: string; name: string };
type Meta = { everyone: boolean; cells: Option[]; ministries: Option[]; statuses: { key: string; name: string }[] };
type Sent = {
  id: string;
  title: string;
  body: string;
  status: "agendado" | "enviado" | "cancelado";
  send_email: boolean;
  send_at: string | null;
  sent_at: string | null;
  recipients: number;
  author: string | null;
  audience: { everyone: boolean; cells: string[]; ministries: string[]; statuses: string[]; age_min: number | null; age_max: number | null };
};

const STATUS = { agendado: "Agendado", enviado: "Enviado", cancelado: "Cancelado" };

function Chips({ options, chosen, onToggle, label }: { options: Option[]; chosen: string[]; onToggle: (id: string) => void; label: string }) {
  if (options.length === 0) return null;
  return (
    <fieldset>
      <legend className="footnote font-medium text-text-secondary mb-1.5 px-1">{label}</legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map((o) => {
          const on = chosen.includes(o.id);
          return (
            <button key={o.id} type="button" aria-pressed={on} onClick={() => onToggle(o.id)} className={cn("min-h-[36px] rounded-full px-3 footnote", on ? "bg-accent text-on-accent" : "bg-fill")}>
              {o.name}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

/** Announcements to a segment of the church, now or scheduled (F1-33). */
export default function AvisosPainelPage() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [sent, setSent] = useState<Sent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [url, setUrl] = useState("");
  const [everyone, setEveryone] = useState(false);
  const [cells, setCells] = useState<string[]>([]);
  const [ministries, setMinistries] = useState<string[]>([]);
  const [statuses, setStatuses] = useState<string[]>([]);
  const [ageMin, setAgeMin] = useState("");
  const [ageMax, setAgeMax] = useState("");
  const [email, setEmail] = useState(false);
  const [schedule, setSchedule] = useState(false);
  const [sendAt, setSendAt] = useState("");
  const [count, setCount] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api<Meta>("/announcements/meta")
      .then(setMeta)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
    api<Sent[]>("/announcements")
      .then(setSent)
      .catch(() => setSent([]));
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const audience = { everyone, cells, ministries, statuses, age_min: ageMin ? Number(ageMin) : null, age_max: ageMax ? Number(ageMax) : null };
  const audienceKey = JSON.stringify(audience);
  const hasAudience = everyone || cells.length > 0 || ministries.length > 0;

  useEffect(() => {
    if (!hasAudience) return;
    const timer = setTimeout(() => {
      api<{ people: number }>("/announcements/count", { method: "POST", body: JSON.parse(audienceKey) })
        .then((r) => setCount(r.people))
        .catch(() => setCount(null));
    }, 300);
    return () => clearTimeout(timer);
  }, [audienceKey, hasAudience]);

  const toggle = (setter: (f: (list: string[]) => string[]) => void) => (id: string) => setter((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));

  async function send() {
    if (!window.confirm(schedule ? "Agendar este aviso?" : `Enviar agora para ${count ?? "o grupo escolhido"} pessoa(s)?`)) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api<Sent>("/announcements", {
        method: "POST",
        body: { title, body, url: url || null, audience, send_email: email, send_at: schedule && sendAt ? `${sendAt}:00` : null },
      });
      setNotice(created.status === "enviado" ? `Aviso enviado para ${created.recipients} pessoa(s).` : "Aviso agendado.");
      setTitle("");
      setBody("");
      setUrl("");
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível enviar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1 className="title-large">Avisos</h1>
      <p className="text-text-secondary mt-1">Comunique-se com o seu grupo sem depender de grupo de WhatsApp. O aviso aparece na central do app e, para quem aceitou, no celular e no e-mail.</p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {notice && <Notice tone="success" title={notice} className="mt-6" />}
      {!meta ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
          <section className="space-y-4 rounded-card bg-surface p-5 shadow-card">
            <h2 className="title-3">Novo aviso</h2>
            <TextField label="Título" value={title} maxLength={150} onChange={(e) => setTitle(e.target.value)} />
            <TextArea label="Texto" hint="Deixe uma linha em branco entre parágrafos." value={body} maxLength={4000} onChange={(e) => setBody(e.target.value)} />
            <TextField label="Link" hint="Opcional. Ex.: página do evento" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" />

            <div className="space-y-3 rounded-control bg-fill p-4">
              <p className="headline">Para quem</p>
              {meta.everyone && <CheckField label="A igreja toda" checked={everyone} onChange={(e) => setEveryone(e.target.checked)} />}
              {!everyone && (
                <>
                  <Chips label="MER HOME" options={meta.cells} chosen={cells} onToggle={toggle(setCells)} />
                  <Chips label="Ministérios" options={meta.ministries} chosen={ministries} onToggle={toggle(setMinistries)} />
                </>
              )}
              <Chips label="Situação (opcional)" options={meta.statuses.map((s) => ({ id: s.key, name: s.name }))} chosen={statuses} onToggle={toggle(setStatuses)} />
              <div className="grid grid-cols-2 gap-3">
                <TextField label="Idade mínima" type="number" min={0} max={120} value={ageMin} onChange={(e) => setAgeMin(e.target.value)} />
                <TextField label="Idade máxima" type="number" min={0} max={120} value={ageMax} onChange={(e) => setAgeMax(e.target.value)} />
              </div>
              {hasAudience && count !== null && <p className="footnote">Alcança {count} pessoa(s).</p>}
            </div>

            <CheckField label="Mandar também por e-mail" hint="Só para quem aceitou receber avisos. Use com moderação." checked={email} onChange={(e) => setEmail(e.target.checked)} />
            <CheckField label="Agendar para depois" checked={schedule} onChange={(e) => setSchedule(e.target.checked)} />
            {schedule && <TextField label="Quando" type="datetime-local" value={sendAt} onChange={(e) => setSendAt(e.target.value)} />}
            <Button loading={busy} disabled={title.trim().length < 3 || body.trim().length < 3 || !hasAudience || (schedule && !sendAt)} onClick={send}>
              {schedule ? "Agendar aviso" : "Enviar agora"}
            </Button>
          </section>

          <section className="self-start">
            <h2 className="title-3 px-1">Enviados e agendados</h2>
            <ul className="mt-3 space-y-3">
              {sent.map((a) => (
                <li key={a.id} className="rounded-card bg-surface p-4 shadow-card">
                  <div className="flex items-start justify-between gap-3">
                    <p className="headline">{a.title}</p>
                    <span className={cn("shrink-0 rounded-full px-2.5 py-1 footnote", a.status === "enviado" ? "bg-success/15 text-success" : a.status === "agendado" ? "bg-accent/15 text-accent-text" : "bg-fill")}>
                      {STATUS[a.status]}
                    </span>
                  </div>
                  <p className="footnote text-text-secondary mt-1">
                    {a.audience.everyone ? "Igreja toda" : [...a.audience.cells, ...a.audience.ministries].join(", ")}
                    {a.status === "enviado" && ` · ${a.recipients} pessoa(s)`}
                    {a.status === "agendado" && a.send_at && ` · ${new Date(a.send_at).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}`}
                    {a.send_email && " · com e-mail"}
                    {a.author && ` · ${a.author}`}
                  </p>
                  {a.status === "agendado" && (
                    <Button size="small" variant="plain" className="mt-1 text-danger" onClick={() => api(`/announcements/${a.id}/cancel`, { method: "POST" }).then(load)}>
                      Cancelar
                    </Button>
                  )}
                </li>
              ))}
              {sent.length === 0 && <li className="px-1 text-text-secondary">Nenhum aviso ainda.</li>}
            </ul>
          </section>
        </div>
      )}
    </>
  );
}
