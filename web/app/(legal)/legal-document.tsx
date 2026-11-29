"use client";

import { useEffect, useState } from "react";

import { Markdown } from "@/components/markdown";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";

type Doc = { title: string; version: string; content_md: string; published_at: string };

/** Always shows the version in force, straight from the API (the same one people accept). */
export function LegalDocument({ kind }: { kind: "termos" | "privacidade" }) {
  const [doc, setDoc] = useState<Doc | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    api<Doc>(`/legal/${kind}`).then(setDoc).catch(() => setError(true));
  }, [kind]);
  if (error) return <Notice tone="error" title="Não foi possível carregar o documento agora." />;
  if (!doc) {
    return (
      <div className="grid place-items-center py-16 text-text-secondary">
        <Spinner size={28} />
      </div>
    );
  }
  return (
    <article>
      <Markdown>{doc.content_md}</Markdown>
      <p className="footnote text-text-secondary mt-10">
        Versão {doc.version}, publicada em {new Date(doc.published_at).toLocaleDateString("pt-BR")}.
      </p>
    </article>
  );
}
