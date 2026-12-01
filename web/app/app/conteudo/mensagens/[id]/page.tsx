"use client";

import { useParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { ReferenceLinks } from "@/components/content/home-cards";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { TextArea } from "@/components/ui/field";
import { api, ApiError } from "@/lib/api";
import { dateLong, type MessageFull } from "@/lib/content";

/** A message: video, audio, outline and the person's private notes (F1-35). */
export default function MensagemPage() {
  return (
    <Suspense>
      <Message />
    </Suspense>
  );
}

function youtubeEmbed(url: string): string | null {
  try {
    const u = new URL(url);
    const id = u.hostname === "youtu.be" ? u.pathname.slice(1) : u.hostname.endsWith("youtube.com") ? (u.searchParams.get("v") ?? (u.pathname.startsWith("/live/") ? u.pathname.slice(6) : null)) : null;
    return id && /^[\w-]{6,20}$/.test(id) ? `https://www.youtube-nocookie.com/embed/${id}` : null;
  } catch {
    return null;
  }
}

function Message() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<MessageFull | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [state, setState] = useState<"saved" | "saving" | "dirty">("saved");
  const loaded = useRef(false);

  useEffect(() => {
    api<MessageFull>(`/content/messages/${id}`)
      .then((full) => {
        setM(full);
        setNote(full.note ?? "");
        loaded.current = true;
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [id]);

  // The note saves by itself a moment after the person stops typing.
  useEffect(() => {
    if (state !== "dirty") return;
    const timer = setTimeout(async () => {
      setState("saving");
      await api(`/me/notes/${id}`, { method: "PUT", body: { body: note } }).catch(() => undefined);
      setState("saved");
    }, 900);
    return () => clearTimeout(timer);
  }, [note, state, id]);

  const embed = m?.youtube_url ? youtubeEmbed(m.youtube_url) : null;
  return (
    <>
      <NavBar title="Mensagem" back={{ href: "/app/conteudo", label: "Conteúdo" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!m ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <>
            <h1 className="title-1 mt-4">{m.title}</h1>
            <p className="text-text-secondary mt-1">
              {dateLong(m.preached_on)}
              {m.preacher && ` · ${m.preacher}`}
              {m.series && ` · ${m.series.title}`}
            </p>
            {embed ? (
              <div className="mt-4 aspect-video overflow-hidden rounded-card bg-black shadow-card">
                <iframe src={embed} title={m.title} className="h-full w-full" allow="encrypted-media; picture-in-picture; fullscreen" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
              </div>
            ) : (
              m.youtube_url && (
                <a href={m.youtube_url} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1.5 text-accent-text">
                  Assistir no YouTube
                  <Icon name="external" size={16} />
                </a>
              )
            )}
            {m.audio_url && (
              <div className="mt-4 rounded-card bg-surface p-4 shadow-card">
                <p className="footnote text-text-secondary mb-2">Só o áudio</p>
                <audio controls preload="none" src={m.audio_url} className="w-full" />
              </div>
            )}
            {m.references.length > 0 && (
              <section className="mt-6 rounded-card bg-surface p-4 shadow-card">
                <h2 className="headline mb-2">Passagens</h2>
                <ReferenceLinks references={m.references} />
              </section>
            )}
            {m.outline && (
              <section className="mt-6">
                <h2 className="title-3 px-1">Esboço</h2>
                <div className="mt-2 space-y-3 rounded-card bg-surface p-4 shadow-card">
                  {m.outline.split("\n\n").map((block, i) => (
                    <p key={i} className="whitespace-pre-line">
                      {block}
                    </p>
                  ))}
                </div>
              </section>
            )}
            <section className="mt-6">
              <div className="flex items-baseline justify-between px-1">
                <h2 className="title-3">Minhas anotações</h2>
                <span className="footnote text-text-secondary">{state === "saving" ? "Salvando…" : state === "dirty" ? "…" : "Salvo"}</span>
              </div>
              <p className="footnote text-text-secondary px-1">Só você vê o que escreve aqui.</p>
              <TextArea
                label="Anotações"
                value={note}
                onChange={(e) => {
                  setNote(e.target.value);
                  setState("dirty");
                }}
                className="mt-2 [&_label]:sr-only [&_textarea]:min-h-[180px]"
              />
              {note && (
                <Button
                  variant="plain"
                  className="mt-1 text-danger"
                  onClick={() => {
                    if (!window.confirm("Apagar suas anotações desta mensagem?")) return;
                    setNote("");
                    setState("dirty");
                  }}
                >
                  Apagar anotações
                </Button>
              )}
            </section>
          </>
        )}
      </main>
    </>
  );
}
