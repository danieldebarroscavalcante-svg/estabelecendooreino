"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { TextArea, TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

type Texts = { subject: string; heading: string; body: string; button_label: string };
type Message = Texts & { kind: string; title: string; description: string; custom: boolean; fields: { key: string; label: string }[] };

/** Texts of the event e-mails, with a live preview (ported from EVENTMER's "Mensagens"). */
export function EventMessages({ slug, canEdit }: { slug: string; canEdit: boolean }) {
  const [items, setItems] = useState<Message[] | null>(null);
  const [kind, setKind] = useState("confirmation");

  const load = useCallback(
    () =>
      api<Message[]>(`/events/${slug}/messages`)
        .then(setItems)
        .catch(() => setItems([])),
    [slug],
  );
  useEffect(() => {
    load();
  }, [load]);

  if (!items) {
    return (
      <div className="grid place-items-center py-12 text-text-secondary">
        <Spinner />
      </div>
    );
  }
  const current = items.find((m) => m.kind === kind) ?? items[0];
  return (
    <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
      <nav aria-label="E-mails do evento" className="space-y-1">
        {items.map((m) => (
          <button
            key={m.kind}
            type="button"
            onClick={() => setKind(m.kind)}
            aria-current={m.kind === current.kind}
            className={cn("block w-full rounded-control px-3 py-2 text-left", m.kind === current.kind ? "bg-surface shadow-card font-medium" : "hover:bg-fill")}
          >
            {m.title}
            {m.custom && <span className="block footnote text-accent-text">personalizado</span>}
          </button>
        ))}
      </nav>
      {current && <Editor key={current.kind} slug={slug} message={current} canEdit={canEdit} onSaved={load} />}
    </div>
  );
}

function Editor({ slug, message, canEdit, onSaved }: { slug: string; message: Message; canEdit: boolean; onSaved: () => Promise<unknown> }) {
  const [texts, setTexts] = useState<Texts>({ subject: message.subject, heading: message.heading, body: message.body, button_label: message.button_label });
  const [preview, setPreview] = useState<{ subject: string; html: string } | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const bodyRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      api<{ subject: string; html: string }>(`/events/${slug}/messages/${message.kind}/preview`, { method: "POST", body: texts })
        .then(setPreview)
        .catch(() => undefined);
    }, 400);
    return () => clearTimeout(timer);
  }, [slug, message.kind, texts]);

  function insertField(key: string) {
    const el = bodyRef.current;
    const token = `{${key}}`;
    if (!el) return setTexts((t) => ({ ...t, body: t.body + token }));
    const start = el.selectionStart ?? texts.body.length;
    const end = el.selectionEnd ?? start;
    setTexts((t) => ({ ...t, body: t.body.slice(0, start) + token + t.body.slice(end) }));
  }

  async function run(promise: Promise<unknown>, ok: string) {
    setBusy(true);
    setNotice(null);
    try {
      await promise;
      setNotice({ tone: "success", text: ok });
      await onSaved();
    } catch (e) {
      setNotice({ tone: "error", text: e instanceof ApiError ? e.message : "Não foi possível concluir." });
    } finally {
      setBusy(false);
    }
  }

  const disabled = !canEdit;
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <section className="space-y-4 rounded-card bg-surface p-5 shadow-card">
        <div>
          <h2 className="title-3">{message.title}</h2>
          <p className="footnote text-text-secondary">{message.description}</p>
        </div>
        <TextField label="Assunto" value={texts.subject} disabled={disabled} onChange={(e) => setTexts({ ...texts, subject: e.target.value })} />
        <TextField label="Título" value={texts.heading} disabled={disabled} onChange={(e) => setTexts({ ...texts, heading: e.target.value })} />
        <TextArea ref={bodyRef} label="Texto" hint="Deixe uma linha em branco entre parágrafos." value={texts.body} disabled={disabled} onChange={(e) => setTexts({ ...texts, body: e.target.value })} className="[&_textarea]:min-h-[200px]" />
        <TextField label="Botão" value={texts.button_label} disabled={disabled} onChange={(e) => setTexts({ ...texts, button_label: e.target.value })} />
        {canEdit && (
          <div>
            <p className="footnote font-medium text-text-secondary px-1">Campos automáticos (toque para inserir no texto)</p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {message.fields.map((f) => (
                <button key={f.key} type="button" onClick={() => insertField(f.key)} className="min-h-[32px] rounded-full bg-fill px-3 footnote" title={f.label}>
                  {`{${f.key}}`} · {f.label}
                </button>
              ))}
            </div>
          </div>
        )}
        {notice && <Notice tone={notice.tone} title={notice.text} />}
        {canEdit && (
          <div className="flex flex-wrap gap-2">
            <Button loading={busy} onClick={() => run(api(`/events/${slug}/messages/${message.kind}`, { method: "PUT", body: texts }), "Texto salvo.")}>
              Salvar
            </Button>
            <Button variant="secondary" disabled={busy} onClick={() => run(api<{ sent_to: string }>(`/events/${slug}/messages/${message.kind}/test`, { method: "POST", body: texts }), "Enviamos um exemplo para o seu e-mail.")}>
              Enviar teste para mim
            </Button>
            {message.custom && (
              <Button
                variant="plain"
                disabled={busy}
                onClick={async () => {
                  if (!window.confirm("Voltar ao texto padrão?")) return;
                  const restored = await api<Message>(`/events/${slug}/messages/${message.kind}`, { method: "DELETE" });
                  setTexts({ subject: restored.subject, heading: restored.heading, body: restored.body, button_label: restored.button_label });
                  await onSaved();
                }}
              >
                Voltar ao padrão
              </Button>
            )}
          </div>
        )}
      </section>
      <section aria-label="Prévia" className="rounded-card bg-surface p-3 shadow-card">
        <p className="px-2 pt-1 footnote text-text-secondary">Prévia com dados de exemplo</p>
        <p className="px-2 headline">{preview?.subject ?? "…"}</p>
        {/* The e-mail HTML is built by the API from escaped text; the sandbox blocks scripts and links. */}
        <iframe title="Prévia do e-mail" sandbox="" srcDoc={preview?.html ?? ""} className="mt-2 h-[640px] w-full rounded-control border border-separator bg-white" />
      </section>
    </div>
  );
}
