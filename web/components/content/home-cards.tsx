"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import type { BibleAvailable, BibleText, Home, Reference } from "@/lib/content";

/** The NVI text inside the app when the license is on; the link to YouVersion stays as the other way to read. */
function InlineText({ reference }: { reference: string }) {
  const [state, setState] = useState<
    "idle" | "loading" | "off" | BibleAvailable
  >("idle");
  const open = () => {
    setState("loading");
    api<BibleText>(`/content/bible?ref=${encodeURIComponent(reference)}`)
      .then((r) => setState(r.available ? r : "off"))
      .catch(() => setState("off"));
  };
  if (state === "idle" || state === "loading") {
    return (
      <Button
        variant="secondary"
        size="small"
        onClick={open}
        loading={state === "loading"}
      >
        Ler aqui
      </Button>
    );
  }
  if (state === "off")
    return (
      <span className="footnote text-text-secondary">
        Texto indisponível agora. Use o link ao lado.
      </span>
    );
  return (
    <div className="basis-full space-y-2">
      {/* Biblica license: the stylesheet comes from YouVersion and the text is shown as it arrives, with the notice. */}
      <link rel="stylesheet" href={state.stylesheet} precedence="default" />
      {state.html.map((html, i) => (
        <article
          key={i}
          data-yv-sdk=""
          data-slot="yv-bible-renderer"
          dangerouslySetInnerHTML={{ __html: html }}
        />
      ))}
      <p className="footnote text-text-secondary">
        {state.attribution}{" "}
        <a
          href={state.biblica_url}
          target="_blank"
          rel="noreferrer"
          className="underline"
        >
          Biblica
        </a>
      </p>
    </div>
  );
}

export function ReferenceLinks({ references }: { references: Reference[] }) {
  return (
    <ul className="space-y-3">
      {references.map((r) => (
        <li
          key={r.text}
          className="flex flex-wrap items-center justify-between gap-2"
        >
          <span className="font-medium">{r.text}</span>
          <span className="flex flex-wrap items-center gap-3 footnote">
            {r.inline && <InlineText reference={r.text} />}
            <a
              href={r.links.nvi}
              target="_blank"
              rel="noreferrer"
              className="text-accent-text"
            >
              Ler na NVI
            </a>
            <a
              href={r.links.any}
              target="_blank"
              rel="noreferrer"
              className="text-text-secondary"
            >
              Outra versão
            </a>
          </span>
        </li>
      ))}
    </ul>
  );
}

/** What the start of the app shows: live now, today's devotional, the streak and today's reading (F1-36, F1-37, F1-38). */
export function ContentHome() {
  const [home, setHome] = useState<Home | null>(null);
  const load = useCallback(
    () =>
      api<Home>("/content/home")
        .then(setHome)
        .catch(() => undefined),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);
  if (!home) return null;

  async function mark(planId: string, day: number) {
    await api(`/me/plans/${planId}/days/${day}`, {
      method: "POST",
      body: { read: true },
    }).catch(() => undefined);
    await load();
  }

  return (
    <>
      {home.live.live_now && home.live.live_url && (
        <a
          href={home.live.live_url}
          target="_blank"
          rel="noreferrer"
          className="mt-4 flex items-center gap-3 rounded-card bg-danger px-4 py-3 text-white shadow-card"
        >
          <span
            className="h-2.5 w-2.5 animate-pulse rounded-full bg-white"
            aria-hidden="true"
          />
          <span className="min-w-0 flex-1">
            <span className="block font-semibold">Ao vivo agora</span>
            <span className="block footnote opacity-90">
              {home.live.service ?? "Culto"} · toque para assistir
            </span>
          </span>
          <Icon name="external" size={18} />
        </a>
      )}
      {home.devotional && (
        <Link
          href="/app/conteudo"
          className="mt-4 block rounded-card bg-surface p-4 shadow-card"
        >
          <p className="footnote text-text-secondary">Devocional de hoje</p>
          <p className="headline mt-0.5">{home.devotional.title}</p>
          {home.devotional.reference && (
            <p className="footnote text-accent-text">
              {home.devotional.reference}
            </p>
          )}
          <p className="line-clamp-2 text-text-secondary mt-1">
            {home.devotional.body}
          </p>
        </Link>
      )}
      {home.reading.map((r) => (
        <section
          key={r.plan.id}
          className="mt-4 rounded-card bg-surface p-4 shadow-card"
        >
          <div className="flex items-baseline justify-between gap-3">
            <p className="headline">
              {r.plan.title} · dia {r.day} de {r.plan.total_days}
            </p>
            {home.streak > 0 && (
              <span className="shrink-0 footnote text-accent-text">
                🔥 {home.streak}{" "}
                {home.streak === 1 ? "dia seguido" : "dias seguidos"}
              </span>
            )}
          </div>
          <div className="mt-2">
            <ReferenceLinks references={r.references} />
          </div>
          <Button
            size="small"
            className="mt-3"
            onClick={() => mark(r.plan.id, r.day)}
          >
            <Icon name="check" size={16} />
            Marcar como lido
          </Button>
        </section>
      ))}
      {home.reading.length === 0 && home.streak > 0 && (
        <p className="mt-4 footnote text-accent-text px-1">
          🔥 {home.streak} {home.streak === 1 ? "dia seguido" : "dias seguidos"}{" "}
          de leitura
        </p>
      )}
    </>
  );
}
