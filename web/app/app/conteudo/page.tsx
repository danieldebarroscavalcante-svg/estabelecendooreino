"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ReferenceLinks } from "@/components/content/home-cards";
import { Icon } from "@/components/ui/icon";
import { LargeTitle } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import {
  dateLong,
  dateShort,
  type Devotional,
  type Live,
  type MessageSummary,
  type PlanSummary,
} from "@/lib/content";

type Tab = "mensagens" | "devocionais" | "planos";

/** Live, messages with notes, devotionals and reading plans (F1-35 to F1-38). */
export default function ConteudoPage() {
  const [tab, setTab] = useState<Tab>("mensagens");
  const [live, setLive] = useState<Live | null>(null);
  useEffect(() => {
    api<Live>("/content/live")
      .then(setLive)
      .catch(() => undefined);
  }, []);

  return (
    <main className="mx-auto max-w-xl px-4 pb-10">
      <LargeTitle subtitle="Mensagens, devocionais e planos de leitura.">
        Conteúdo
      </LargeTitle>
      {live?.channel_url && (
        <a
          href={
            live.live_now
              ? (live.live_url ?? live.channel_url)
              : live.channel_url
          }
          target="_blank"
          rel="noreferrer"
          className="mt-2 flex items-center gap-3 rounded-card bg-surface px-4 py-3 shadow-card"
        >
          <span
            className={
              live.live_now
                ? "h-2.5 w-2.5 animate-pulse rounded-full bg-danger"
                : "h-2.5 w-2.5 rounded-full bg-fill"
            }
            aria-hidden="true"
          />
          <span className="min-w-0 flex-1">
            <span className="block font-medium">
              {live.live_now ? "Ao vivo agora" : "Culto ao vivo"}
            </span>
            <span className="block footnote text-text-secondary">
              {live.live_now
                ? `${live.service ?? "Culto"} · toque para assistir`
                : "Os cultos passam no canal do YouTube"}
            </span>
          </span>
          <Icon name="external" size={18} className="text-text-secondary" />
        </a>
      )}
      <div className="mt-4">
        <Segmented<Tab>
          label="Conteúdo"
          value={tab}
          onChange={setTab}
          options={[
            { value: "mensagens", label: "Mensagens" },
            { value: "devocionais", label: "Devocionais" },
            { value: "planos", label: "Planos" },
          ]}
        />
      </div>
      <div className="mt-4">
        {tab === "mensagens" && <Messages />}
        {tab === "devocionais" && <Devotionals />}
        {tab === "planos" && <Plans />}
      </div>
    </main>
  );
}

function useList<T>(path: string): { items: T[] | null; error: string | null } {
  const [items, setItems] = useState<T[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<T[]>(path)
      .then(setItems)
      .catch((e) =>
        setError(
          e instanceof ApiError ? e.message : "Não foi possível carregar.",
        ),
      );
  }, [path]);
  return { items, error };
}

function Loading() {
  return (
    <div className="grid place-items-center py-12 text-text-secondary">
      <Spinner />
    </div>
  );
}

function Messages() {
  const { items, error } = useList<MessageSummary>("/content/messages");
  if (error) return <Notice tone="error" title={error} />;
  if (!items) return <Loading />;
  if (items.length === 0)
    return (
      <p className="px-1 text-text-secondary">
        As mensagens aparecem aqui assim que forem publicadas.
      </p>
    );
  return (
    <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
      {items.map((m) => (
        <li key={m.id}>
          <Link
            href={`/app/conteudo/mensagens/${m.id}`}
            className="flex min-h-[64px] items-center justify-between gap-3 px-4 py-3"
          >
            <span className="min-w-0">
              <span className="block font-medium">{m.title}</span>
              <span className="block footnote text-text-secondary">
                {dateShort(m.preached_on)}
                {m.preacher && ` · ${m.preacher}`}
                {m.series && ` · ${m.series.title}`}
              </span>
            </span>
            <Icon
              name="chevron"
              size={16}
              className="shrink-0 text-text-secondary"
            />
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Devotionals() {
  const { items, error } = useList<Devotional>("/content/devotionals");
  const [open, setOpen] = useState<Devotional | null>(null);
  if (error) return <Notice tone="error" title={error} />;
  if (!items) return <Loading />;
  if (items.length === 0)
    return (
      <p className="px-1 text-text-secondary">
        Os devocionais aparecem no dia em que forem publicados.
      </p>
    );
  return (
    <>
      <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {items.map((d) => (
          <li key={d.id}>
            <button
              type="button"
              onClick={() => setOpen(d)}
              className="flex min-h-[64px] w-full items-center justify-between gap-3 px-4 py-3 text-left"
            >
              <span className="min-w-0">
                <span className="block font-medium">{d.title}</span>
                <span className="block footnote text-text-secondary">
                  {dateLong(d.publish_on)}
                  {d.reference && ` · ${d.reference}`}
                </span>
              </span>
              <Icon
                name="chevron"
                size={16}
                className="shrink-0 text-text-secondary"
              />
            </button>
          </li>
        ))}
      </ul>
      <Sheet
        open={open !== null}
        onClose={() => setOpen(null)}
        title={open?.title ?? ""}
      >
        {open && (
          <div className="space-y-4">
            <p className="footnote text-text-secondary">
              {dateLong(open.publish_on)}
              {open.author && ` · ${open.author}`}
            </p>
            {open.reference && open.links && (
              <ReferenceLinks
                references={[
                  {
                    text: open.reference,
                    links: open.links,
                    inline: open.inline,
                  },
                ]}
              />
            )}
            {open.body.split("\n\n").map((p, i) => (
              <p key={i} className="whitespace-pre-line">
                {p}
              </p>
            ))}
          </div>
        )}
      </Sheet>
    </>
  );
}

function Plans() {
  const [data, setData] = useState<{
    plans: PlanSummary[];
    streak: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<{ plans: PlanSummary[]; streak: number }>("/content/plans")
      .then(setData)
      .catch((e) =>
        setError(
          e instanceof ApiError ? e.message : "Não foi possível carregar.",
        ),
      );
  }, []);
  if (error) return <Notice tone="error" title={error} />;
  if (!data) return <Loading />;
  if (data.plans.length === 0)
    return (
      <p className="px-1 text-text-secondary">
        Os planos de leitura aparecem aqui quando a igreja publicar.
      </p>
    );
  return (
    <>
      {data.streak > 0 && (
        <p className="mb-3 px-1 text-accent-text">
          🔥 {data.streak} {data.streak === 1 ? "dia seguido" : "dias seguidos"}{" "}
          de leitura
        </p>
      )}
      <ul className="space-y-3">
        {data.plans.map((p) => (
          <li key={p.id}>
            <Link
              href={`/app/conteudo/planos/${p.id}`}
              className="block rounded-card bg-surface p-4 shadow-card"
            >
              <p className="headline">{p.title}</p>
              {p.description && (
                <p className="footnote text-text-secondary">{p.description}</p>
              )}
              <div
                className="mt-3 h-2 overflow-hidden rounded-full bg-fill"
                aria-hidden="true"
              >
                <div
                  className="h-full rounded-full bg-accent"
                  style={{
                    width: `${p.enrolled ? Math.round((p.done / Math.max(1, p.total_days)) * 100) : 0}%`,
                  }}
                />
              </div>
              <p className="footnote mt-2">
                {p.finished
                  ? "Concluído 🎉"
                  : p.enrolled
                    ? `${p.done} de ${p.total_days} dias · próximo: dia ${p.next_day}`
                    : `${p.total_days} dias · toque para começar`}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
