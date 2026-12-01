"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import { dateLong, youtubeEmbed } from "@/lib/content";
import type { SiteMessage } from "@/lib/site";

export default function MensagemPublicaPage() {
  return (
    <Suspense fallback={<div className="min-h-[70vh]" />}>
      <Message />
    </Suspense>
  );
}

function Message() {
  const { id } = useParams<{ id: string }>();
  const [m, setM] = useState<SiteMessage | null>(null);
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    api<SiteMessage>(`/public/messages/${id}`)
      .then(setM)
      .catch(() => setMissing(true));
  }, [id]);

  if (missing) return <Notice tone="error" title="Mensagem não encontrada" />;
  if (!m)
    return (
      <div className="grid min-h-[70vh] place-items-center text-text-secondary" role="status" aria-label="Carregando">
        <Spinner size={28} />
      </div>
    );
  const embed = m.youtube_url ? youtubeEmbed(m.youtube_url) : null;
  return (
    <article className="mx-auto min-h-[70vh] max-w-2xl">
      <Link href="/mensagens" className="inline-flex min-h-[44px] items-center text-accent-text">
        Todas as mensagens
      </Link>
      <h1 className="title-1 mt-2">{m.title}</h1>
      <p className="mt-1 text-text-secondary">
        {dateLong(m.preached_on)}
        {m.preacher && ` · ${m.preacher}`}
        {m.series && ` · ${m.series}`}
      </p>
      {embed ? (
        <VideoFacade embed={embed} title={m.title} />
      ) : (
        m.youtube_url && (
          <a href={m.youtube_url} target="_blank" rel="noreferrer" className="mt-6 inline-flex min-h-[44px] items-center gap-1.5 text-accent-text">
            Assistir no YouTube
            <Icon name="external" size={16} />
          </a>
        )
      )}
      {m.audio_url && (
        <div className="mt-6 rounded-card bg-surface p-4 shadow-card">
          <p className="footnote text-text-secondary mb-2">Só o áudio</p>
          <audio controls preload="none" src={m.audio_url} className="w-full" />
        </div>
      )}
    </article>
  );
}

/** Loads the YouTube player only when asked: keeps the page fast and sends nothing to Google until then. */
function VideoFacade({ embed, title }: { embed: string; title: string }) {
  const [playing, setPlaying] = useState(false);
  return (
    <div className="mt-6 aspect-video overflow-hidden rounded-card bg-black shadow-card">
      {playing ? (
        <iframe src={`${embed}?autoplay=1`} title={title} className="h-full w-full" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
      ) : (
        <button type="button" onClick={() => setPlaying(true)} className="flex h-full w-full flex-col items-center justify-center gap-3 text-white" aria-label={`Assistir: ${title}`}>
          <span className="grid h-16 w-16 place-items-center rounded-full bg-white/20 text-3xl" aria-hidden="true">
            ▶
          </span>
          <span className="font-medium">Assistir ao vídeo</span>
        </button>
      )}
    </div>
  );
}
