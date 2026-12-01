"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { disablePush, enablePush, pushState, type PushState } from "@/lib/push";

type Item = { id: string; topic: string; title: string; body: string; url: string | null; created_at: string; read: boolean; is_announcement: boolean; author?: string | null };
type Data = { items: Item[]; unread: number; preferences: Record<string, boolean>; topics: Record<string, string>; push_key: string | null; devices: number };

const TOPIC_ICON: Record<string, "people" | "calendar" | "ticket" | "heart" | "info"> = { avisos: "info", escalas: "calendar", eventos: "ticket", contribuicoes: "heart", cuidado: "people" };

function when(iso: string): string {
  const d = new Date(iso);
  const today = new Date();
  const same = d.toDateString() === today.toDateString();
  return same ? d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
}

/** Notification center, phone notifications and topics (F1-32). */
export default function AvisosPage() {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<Item | null>(null);

  const load = useCallback(
    () =>
      api<Data>("/me/notifications")
        .then(setData)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function show(item: Item) {
    const full = await api<Item>(`/me/notifications/${item.id}`).catch(() => item);
    if (!full.is_announcement && full.url && full.url.startsWith("/")) {
      window.location.assign(full.url);
      return;
    }
    setOpen(full);
    load();
  }

  return (
    <>
      <NavBar title="Avisos" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!data ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <>
            <PushCard data={data} onChange={load} />
            <div className="mt-6 flex items-center justify-between px-1">
              <h1 className="title-2">Avisos e notificações</h1>
              {data.unread > 0 && (
                <Button size="small" variant="plain" onClick={() => api("/me/notifications/read", { method: "POST", body: {} }).then(load)}>
                  Marcar tudo como lido
                </Button>
              )}
            </div>
            {data.items.length === 0 ? (
              <div className="mt-3 rounded-card bg-surface p-6 text-center shadow-card">
                <Icon name="info" size={36} className="mx-auto text-accent-text" />
                <p className="headline mt-3">Nada por aqui ainda</p>
                <p className="footnote text-text-secondary mt-1">Avisos da igreja, das suas escalas e dos seus grupos aparecem aqui.</p>
              </div>
            ) : (
              <ul className="mt-3 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
                {data.items.map((item) => (
                  <li key={item.id}>
                    <button type="button" onClick={() => show(item)} className="flex w-full gap-3 px-4 py-3 text-left">
                      <span className={cn("mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-full", item.read ? "bg-fill text-text-secondary" : "bg-accent/15 text-accent-text")}>
                        <Icon name={TOPIC_ICON[item.topic] ?? "info"} size={18} />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline justify-between gap-2">
                          <span className={cn("truncate", !item.read && "font-semibold")}>{item.title}</span>
                          <span className="shrink-0 footnote text-text-secondary">{when(item.created_at)}</span>
                        </span>
                        <span className="block line-clamp-2 footnote text-text-secondary">{item.body}</span>
                      </span>
                      {!item.read && <span className="mt-2 h-2.5 w-2.5 shrink-0 rounded-full bg-accent" aria-label="Não lido" />}
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <Topics data={data} onChange={load} />
          </>
        )}
      </main>
      <Sheet open={open !== null} onClose={() => setOpen(null)} title={open?.title ?? ""}>
        {open && (
          <div className="space-y-4">
            <p className="footnote text-text-secondary">
              {new Date(open.created_at).toLocaleString("pt-BR", { day: "2-digit", month: "long", hour: "2-digit", minute: "2-digit" })}
              {open.author && ` · ${open.author}`}
            </p>
            {open.body.split("\n\n").map((paragraph, i) => (
              <p key={i} className="whitespace-pre-line">
                {paragraph}
              </p>
            ))}
            {open.url && (
              <a href={open.url} target={open.url.startsWith("https://") ? "_blank" : undefined} rel="noreferrer" className="inline-flex items-center gap-1.5 text-accent-text">
                Abrir link
                <Icon name="external" size={16} />
              </a>
            )}
          </div>
        )}
      </Sheet>
    </>
  );
}

function PushCard({ data, onChange }: { data: Data; onChange: () => Promise<unknown> }) {
  const [state, setState] = useState<PushState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    pushState()
      .then(setState)
      .catch(() => setState("unsupported"));
  }, []);

  if (!data.push_key || state === null) return null;
  if (state === "ios-install") {
    return (
      <section className="mt-4 rounded-card bg-surface p-5 shadow-card">
        <h2 className="headline">Receber avisos no iPhone</h2>
        <p className="footnote text-text-secondary mt-1">No iPhone, as notificações funcionam com o app instalado na tela de início (iOS 16.4 ou mais novo):</p>
        <ol className="mt-3 space-y-1.5 footnote">
          <li>
            1. Toque em <strong>Compartilhar</strong> (o quadrado com a seta, na barra do Safari).
          </li>
          <li>
            2. Escolha <strong>Adicionar à Tela de Início</strong> e depois <strong>Adicionar</strong>.
          </li>
          <li>3. Abra o MER pelo ícone novo e volte aqui para ativar.</li>
        </ol>
      </section>
    );
  }
  if (state === "unsupported") return null;

  async function run(action: () => Promise<PushState>) {
    setBusy(true);
    setError(null);
    try {
      setState(await action());
      await onChange();
    } catch {
      setError("Não foi possível mudar as notificações neste aparelho.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mt-4 rounded-card bg-surface p-5 shadow-card">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="headline">Notificações no celular</h2>
          <p className="footnote text-text-secondary mt-1">
            {state === "on" ? "Ligadas neste aparelho." : state === "denied" ? "Bloqueadas nas configurações do aparelho. Libere em Ajustes → Notificações." : "Receba avisos, escalas e comprovantes na hora."}
          </p>
        </div>
        <Icon name="info" size={22} className="shrink-0 text-accent-text" />
      </div>
      {error && <Notice tone="error" title={error} className="mt-3" />}
      <div className="mt-4 flex flex-wrap gap-2">
        {state === "off" && (
          <Button loading={busy} onClick={() => run(() => enablePush(data.push_key!))}>
            Ativar notificações
          </Button>
        )}
        {state === "on" && (
          <>
            <Button variant="secondary" disabled={busy} onClick={() => api("/me/push/test", { method: "POST" }).then(onChange)}>
              Enviar um teste
            </Button>
            <Button variant="plain" disabled={busy} onClick={() => run(disablePush)}>
              Desligar neste aparelho
            </Button>
          </>
        )}
      </div>
    </section>
  );
}

function Topics({ data, onChange }: { data: Data; onChange: () => Promise<unknown> }) {
  return (
    <section className="mt-8">
      <h2 className="title-3 px-1">O que chega no celular</h2>
      <p className="footnote text-text-secondary mt-1 px-1">Tudo continua aqui na central. Desligar um tema só tira o aviso do celular.</p>
      <ul className="mt-3 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {Object.entries(data.topics).map(([key, label]) => (
          <li key={key} className="flex min-h-[52px] items-center justify-between gap-3 px-4">
            <span>{label}</span>
            <Toggle label={label} checked={data.preferences[key] ?? true} onChange={(v) => api("/me/notifications/preferences", { method: "PUT", body: { topics: { [key]: v } } }).then(onChange)} />
          </li>
        ))}
      </ul>
    </section>
  );
}
