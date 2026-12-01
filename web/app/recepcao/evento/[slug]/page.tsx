"use client";

import { useParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState, type FormEvent } from "react";

import { Logo } from "@/components/brand/logo";
import { QrScanner } from "@/components/services/qr-scanner";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { AGE_LABEL, type ReceptionOrder, type ReceptionSummary, type ScanResult } from "@/lib/events";
import { time } from "@/lib/services";

type Me = { name: string; event_title: string; can_undo_any: boolean };
type Mode = "qr" | "nome";

const storageKey = (slug: string) => `mer:recepcao:${slug}`;

function readToken(slug: string): string | null {
  try {
    return sessionStorage.getItem(storageKey(slug));
  } catch {
    return null;
  }
}

/**
 * Event reception (ported from EVENTMER). Volunteers enter with their name and the reception code;
 * the event team signed in to the system enters straight away.
 */
export default function RecepcaoEventoPage() {
  return (
    <Suspense>
      <Reception />
    </Suspense>
  );
}

function Reception() {
  const { slug } = useParams<{ slug: string }>();
  const [token, setToken] = useState<string | null>(() => readToken(slug));
  const [me, setMe] = useState<Me | null>(null);
  const [checking, setChecking] = useState(true);

  const call = useCallback(
    <T,>(path: string, options: { method?: string; body?: unknown } = {}) =>
      api<T>(`/event-reception/${slug}${path}`, { ...options, headers: token ? { "X-Reception-Token": token } : undefined }),
    [slug, token],
  );

  useEffect(() => {
    let alive = true;
    call<Me>("/me")
      .then((m) => alive && setMe(m))
      .catch(() => alive && setMe(null))
      .finally(() => alive && setChecking(false));
    return () => {
      alive = false;
    };
  }, [call]);

  function signedIn(newToken: string) {
    try {
      sessionStorage.setItem(storageKey(slug), newToken);
    } catch {
      /* private mode: stays in memory */
    }
    setChecking(true);
    setToken(newToken);
  }

  function leave() {
    try {
      sessionStorage.removeItem(storageKey(slug));
    } catch {
      /* nothing stored */
    }
    setToken(null);
    setMe(null);
  }

  return (
    <div className="min-h-dvh bg-bg-subtle">
      <main className="mx-auto w-full max-w-md px-4 pt-[max(1.5rem,env(safe-area-inset-top))] pb-10">
        {checking ? (
          <div className="grid place-items-center py-24 text-text-secondary">
            <Spinner size={28} />
          </div>
        ) : me ? (
          <Desk me={me} call={call} onLeave={token ? leave : undefined} />
        ) : (
          <Login slug={slug} onDone={signedIn} />
        )}
      </main>
    </div>
  );
}

function Login({ slug, onDone }: { slug: string; onDone: (token: string) => void }) {
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ token: string }>(`/event-reception/${slug}/login`, { method: "POST", body: { name, code } });
      onDone(r.token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível entrar.");
      setBusy(false);
    }
  }

  return (
    <>
      <div className="mt-8 flex flex-col items-center gap-3 text-center">
        <Logo size={56} />
        <h1 className="title-1">Recepção do evento</h1>
        <p className="text-text-secondary">Peça o código da recepção à coordenação do evento.</p>
      </div>
      <form onSubmit={submit} className="mt-8 space-y-4">
        <div className="space-y-4 rounded-card bg-surface p-5 shadow-card">
          <TextField label="Seu nome" hint="Aparece em cada entrada que você registrar" value={name} onChange={(e) => setName(e.target.value)} autoComplete="given-name" />
          <TextField label="Código da recepção" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} autoCapitalize="characters" autoComplete="off" className="font-mono" />
        </div>
        {error && <Notice tone="error" title={error} />}
        <Button type="submit" size="large" block loading={busy} disabled={name.trim().length < 2 || code.trim().length < 4}>
          Entrar
        </Button>
      </form>
    </>
  );
}

type Call = <T>(path: string, options?: { method?: string; body?: unknown }) => Promise<T>;

function Desk({ me, call, onLeave }: { me: Me; call: Call; onLeave?: () => void }) {
  const [mode, setMode] = useState<Mode>("qr");
  const [summary, setSummary] = useState<ReceptionSummary | null>(null);
  const [result, setResult] = useState<ScanResult | null>(null);
  const [order, setOrder] = useState<ReceptionOrder | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deviceId] = useState(() => crypto.randomUUID().slice(0, 8));

  useEffect(() => {
    call<ReceptionSummary>("/summary")
      .then(setSummary)
      .catch(() => undefined);
  }, [call]);

  async function run<T>(promise: Promise<T>): Promise<T | null> {
    setBusy(true);
    setError(null);
    try {
      return await promise;
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Sem conexão. Tente de novo.");
      return null;
    } finally {
      setBusy(false);
    }
  }

  const onCode = useCallback(
    async (qr: string) => {
      const r = await run(call<ScanResult>("/scan", { method: "POST", body: { qr, device_id: deviceId } }));
      if (!r) return;
      setResult(r);
      setOrder(r.order);
      setSummary(r.summary);
      if (navigator.vibrate) navigator.vibrate(r.result === "ok" ? 60 : [80, 60, 80]);
    },
    [call, deviceId],
  );

  async function refreshSummary() {
    const s = await call<ReceptionSummary>("/summary").catch(() => null);
    if (s) setSummary(s);
  }

  async function checkIn(ticketId: string) {
    const r = await run(call<ScanResult>(`/tickets/${ticketId}/checkin`, { method: "POST" }));
    if (r) {
      setOrder(r.order);
      setSummary(r.summary);
    }
  }

  async function checkInFamily(code: string) {
    const o = await run(call<ReceptionOrder>(`/orders/${code}/checkin`, { method: "POST" }));
    if (o) {
      setOrder(o);
      refreshSummary();
    }
  }

  async function undo(ticketId: string) {
    const o = await run(call<ReceptionOrder>(`/tickets/${ticketId}/undo`, { method: "POST" }));
    if (o) {
      setOrder(o);
      refreshSummary();
    }
  }

  return (
    <>
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="footnote text-text-secondary">Recepção · {me.name}</p>
          <h1 className="title-2 truncate">{me.event_title}</h1>
        </div>
        {onLeave && (
          <Button size="small" variant="plain" onClick={onLeave}>
            Sair
          </Button>
        )}
      </header>

      {summary && (
        <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
          {[
            ["Presentes", summary.present],
            ["Inscritos", summary.registered],
            ["Lugares", summary.capacity],
          ].map(([label, value]) => (
            <div key={label} className="rounded-card bg-surface px-2 py-3 shadow-card">
              <dt className="footnote text-text-secondary">{label}</dt>
              <dd className="title-2 tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      )}

      <Segmented<Mode>
        label="Modo da recepção"
        value={mode}
        onChange={(m) => {
          setMode(m);
          setResult(null);
          setOrder(null);
        }}
        options={[
          { value: "qr", label: "Ler QR" },
          { value: "nome", label: "Buscar nome" },
        ]}
      />

      {error && <Notice tone="error" title={error} className="mt-4" />}

      {mode === "qr" ? (
        <div className="mt-4 space-y-4">
          <QrScanner onCode={onCode} paused={busy} />
          {result ? <Banner result={result} /> : <p className="footnote text-center text-text-secondary">Aponte para o QR do ingresso, no celular ou no papel.</p>}
        </div>
      ) : (
        <NameSearch call={call} onPick={(o) => setOrder(o)} />
      )}

      {order && <Family order={order} canUndoAny={me.can_undo_any} me={me.name} busy={busy} onCheckIn={checkIn} onFamily={checkInFamily} onUndo={undo} />}
    </>
  );
}

function Banner({ result }: { result: ScanResult }) {
  const tone = result.result === "ok" ? "bg-success text-white" : result.result === "already" ? "bg-warning text-black" : "bg-danger text-white";
  return (
    <div role="status" aria-live="assertive" className={cn("rounded-card px-5 py-4 text-center", tone)}>
      <p className="title-2">{result.message}</p>
      {result.ticket && (
        <p className="mt-1 headline">
          {result.ticket.name}
          {result.ticket.priority && " · prioridade"}
        </p>
      )}
    </div>
  );
}

function NameSearch({ call, onPick }: { call: Call; onPick: (o: ReceptionOrder) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<ReceptionOrder[]>([]);

  useEffect(() => {
    if (query.trim().length < 2) return;
    const timer = setTimeout(() => {
      call<ReceptionOrder[]>(`/search?q=${encodeURIComponent(query)}`)
        .then(setResults)
        .catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, call]);

  return (
    <div className="mt-4 space-y-3">
      <SearchField value={query} onChange={setQuery} placeholder="Nome, responsável ou código" label="Buscar inscrição" />
      <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {(query.trim().length < 2 ? [] : results).map((o) => (
          <li key={o.code}>
            <button type="button" className="flex min-h-[56px] w-full items-center justify-between gap-3 px-4 py-2 text-left" onClick={() => onPick(o)}>
              <span className="min-w-0">
                <span className="block truncate font-medium">{o.buyer_name}</span>
                <span className="block truncate footnote text-text-secondary">{o.tickets.map((t) => t.name).join(", ")}</span>
              </span>
              <span className="shrink-0 footnote text-text-secondary">
                {o.tickets.filter((t) => t.status === "used").length}/{o.tickets.filter((t) => t.status !== "cancelled").length}
              </span>
            </button>
          </li>
        ))}
        {query.trim().length >= 2 && results.length === 0 && <li className="px-4 py-6 text-center text-text-secondary">Ninguém encontrado.</li>}
      </ul>
    </div>
  );
}

function Family({
  order,
  canUndoAny,
  me,
  busy,
  onCheckIn,
  onFamily,
  onUndo,
}: {
  order: ReceptionOrder;
  canUndoAny: boolean;
  me: string;
  busy: boolean;
  onCheckIn: (id: string) => void;
  onFamily: (code: string) => void;
  onUndo: (id: string) => void;
}) {
  const waiting = order.tickets.filter((t) => t.status === "valid");
  return (
    <section className="mt-4 rounded-card bg-surface p-4 shadow-card" aria-label={`Inscrição de ${order.buyer_name}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="headline">{order.buyer_name}</p>
          <p className="footnote font-mono text-text-secondary">{order.code}</p>
        </div>
        {waiting.length > 1 && (
          <Button size="small" disabled={busy} onClick={() => onFamily(order.code)}>
            Entrar todos ({waiting.length})
          </Button>
        )}
      </div>
      <ul className="mt-2 divide-y divide-separator/70">
        {order.tickets.map((t) => (
          <li key={t.id} className="flex min-h-[56px] items-center justify-between gap-3 py-2">
            <span className={cn("min-w-0", t.status === "cancelled" && "text-text-secondary line-through")}>
              <span className="block font-medium">
                {t.name}
                {t.priority && <span className="ml-2 rounded-full bg-accent/15 px-2 py-0.5 footnote text-accent-text">Prioridade</span>}
              </span>
              <span className="block footnote text-text-secondary">
                {AGE_LABEL[t.age_group] ?? t.age_group}
                {t.accessibility_need && ` · ${t.accessibility_need}`}
                {t.status === "used" && t.checked_in_at && ` · entrou às ${time(t.checked_in_at)}${t.checked_in_by ? ` (${t.checked_in_by})` : ""}`}
              </span>
            </span>
            {t.status === "valid" && (
              <Button size="small" disabled={busy} onClick={() => onCheckIn(t.id)}>
                <Icon name="check" size={16} />
                Entrar
              </Button>
            )}
            {t.status === "used" && (canUndoAny || t.checked_in_by === me) && (
              <Button size="small" variant="plain" disabled={busy} onClick={() => onUndo(t.id)}>
                Desfazer
              </Button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
