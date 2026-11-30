"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, Suspense, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { Markdown } from "@/components/markdown";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";

import { api, ApiError, type Me } from "./api";

const SessionContext = createContext<{ me: Me; reload: () => void } | null>(null);

export function useSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession fora de <SessionGate>");
  return value;
}

/**
 * Loads the signed-in person. Without a session, sends them to /entrar and back afterwards.
 * The Suspense boundary lets routes with a dynamic segment (/familia/[id]) prerender their shell.
 */
export function SessionGate({ children }: { children: ReactNode }) {
  return (
    <Suspense fallback={<GateLoading />}>
      <Gate>{children}</Gate>
    </Suspense>
  );
}

function GateLoading() {
  return (
    <div className="grid min-h-dvh place-items-center text-text-secondary">
      <Spinner size={28} />
    </div>
  );
}

function Gate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    let alive = true;
    api<Me>("/me")
      .then((data) => alive && setMe(data))
      .catch((e) => {
        if (!alive) return;
        if (e instanceof ApiError && e.status === 401) router.replace(`/entrar?next=${encodeURIComponent(pathname)}`);
        else setError(e instanceof ApiError ? e.message : "Não foi possível carregar. Confira sua conexão.");
      });
    return () => {
      alive = false;
    };
  }, [pathname, router, version]);

  if (error) {
    return (
      <div className="mx-auto max-w-md p-6 pt-24">
        <Notice tone="error" title="Não deu para abrir agora">
          {error}
        </Notice>
        <Button className="mt-4" onClick={() => location.reload()}>
          Tentar de novo
        </Button>
      </div>
    );
  }
  if (!me) {
    return (
      <div className="grid min-h-dvh place-items-center text-text-secondary">
        <Spinner size={28} />
      </div>
    );
  }
  return (
    <SessionContext.Provider value={{ me, reload }}>
      {/* Screens load their data only after the terms are accepted; otherwise they would keep a 428 error. */}
      {me.legal_pending.length > 0 || me.consents_missing.length > 0 ? (
        <div className="min-h-dvh bg-bg-subtle">
          <LegalGate pending={me.legal_pending} missing={me.consents_missing} onAccepted={reload} />
        </div>
      ) : (
        children
      )}
    </SessionContext.Provider>
  );
}

type LegalDoc = { id: number; kind: string; version: string; title: string; content_md?: string };
type Purpose = { purpose: string; label: string; description: string; legal_basis: string };

/** Terms not yet accepted, or the required consent missing: both come before anything else. */
function LegalGate({ pending, missing, onAccepted }: { pending: number[]; missing: string[]; onAccepted: () => void }) {
  const [docs, setDocs] = useState<LegalDoc[]>([]);
  const [purposes, setPurposes] = useState<Purpose[]>([]);
  const [agreed, setAgreed] = useState(false);
  const [reading, setReading] = useState<LegalDoc | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (pending.length) api<LegalDoc[]>("/legal").then((all) => setDocs(all.filter((d) => pending.includes(d.id))));
    if (missing.length) api<{ consents: Purpose[] }>("/me/privacy").then((data) => setPurposes(data.consents.filter((c) => missing.includes(c.purpose))));
  }, [pending, missing]);

  async function open(doc: LegalDoc) {
    setReading(await api<LegalDoc>(`/legal/${doc.kind}`));
  }

  async function accept() {
    setBusy(true);
    setError(null);
    try {
      if (pending.length) await api("/me/legal/accept", { method: "POST", body: { document_ids: pending } });
      for (const purpose of missing) await api(`/me/consents/${purpose}`, { method: "PUT", body: { granted: true } });
      onAccepted();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível registrar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Sheet open={!reading} onClose={() => undefined} title="Antes de continuar" dismissible={false}>
        {pending.length > 0 && (
          <>
            <p className="text-text-secondary">Leia e aceite os documentos abaixo. Eles explicam como o app funciona e como a igreja cuida dos seus dados.</p>
            <ul className="my-4 space-y-2">
              {docs.map((doc) => (
                <li key={doc.id}>
                  <Button variant="secondary" block onClick={() => open(doc)}>
                    Ler: {doc.title}
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
        {purposes.map((p) => (
          <div key={p.purpose} className="my-4 rounded-control bg-surface-raised px-4 py-3">
            <p className="headline">{p.label}</p>
            <p className="footnote text-text-secondary">{p.description}</p>
            <p className="caption text-text-secondary mt-1">{p.legal_basis}</p>
          </div>
        ))}
        <label className="my-4 flex items-start gap-3">
          <input type="checkbox" className="mt-1 h-5 w-5 shrink-0 accent-[var(--accent)]" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
          <span>{pending.length > 0 && missing.length > 0 ? "Li e aceito os documentos e autorizo o registro da minha participação." : pending.length > 0 ? "Li e aceito os documentos." : "Autorizo o registro da minha participação."}</span>
        </label>
        {error && <Notice tone="error" title={error} className="mb-4" />}
        <Button block size="large" loading={busy} disabled={!agreed} onClick={accept}>
          Continuar
        </Button>
      </Sheet>
      <Sheet open={!!reading} onClose={() => setReading(null)} title={reading?.title ?? ""}>
        {reading?.content_md && <Markdown>{reading.content_md}</Markdown>}
      </Sheet>
    </>
  );
}
