"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { QrScanner } from "@/components/services/qr-scanner";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Segmented } from "@/components/ui/segmented";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { time, type ServiceItem } from "@/lib/services";

type Result = { result: "green" | "amber" | "red"; name?: string; message?: string };
type Mode = "qr" | "nome" | "contagem";

const TONES = {
  green: "bg-[#1E8E3E] text-white",
  amber: "bg-[#F9AB00] text-[#1D1D1F]",
  red: "bg-[#D93025] text-white",
};

/** Reception at the door (F1-16, F1-18): reads cards, finds people by name and counts the audience. */
export default function RecepcaoPage() {
  const [services, setServices] = useState<ServiceItem[] | null>(null);
  const [serviceId, setServiceId] = useState("");
  const [mode, setMode] = useState<Mode>("qr");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<ServiceItem[]>("/services?days=1")
      .then((list) => {
        const withAttendance = list.filter((s) => s.takes_attendance && s.status === "agendado");
        setServices(withAttendance);
        const now = Date.now();
        const open = withAttendance.find((s) => new Date(s.checkin_opens_at).getTime() <= now && now <= new Date(s.ends_at).getTime());
        setServiceId((open ?? withAttendance[0])?.id ?? "");
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar os cultos."));
  }, []);

  return (
    <>
      <h1 className="title-large">Recepção</h1>
      <p className="text-text-secondary mt-1">Leia a carteirinha, procure pelo nome se precisar e conte o público.</p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!services ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : services.length === 0 ? (
        <p className="mt-8 rounded-card bg-surface p-8 text-center text-text-secondary shadow-card">Nenhum culto com presença hoje.</p>
      ) : (
        <div className="mt-6 max-w-md space-y-5">
          <SelectField label="Culto" surface="canvas" value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
            {services.map((s) => (
              <option key={s.id} value={s.id}>
                {time(s.starts_at)} · {s.name}
              </option>
            ))}
          </SelectField>
          <Segmented<Mode>
            label="Modo da recepção"
            value={mode}
            onChange={setMode}
            options={[
              { value: "qr", label: "Carteirinha" },
              { value: "nome", label: "Nome" },
              { value: "contagem", label: "Contagem" },
            ]}
          />
          {serviceId && mode === "qr" && <ScanMode key={serviceId} serviceId={serviceId} />}
          {serviceId && mode === "nome" && <NameMode key={serviceId} serviceId={serviceId} />}
          {serviceId && mode === "contagem" && <CountMode key={serviceId} serviceId={serviceId} />}
        </div>
      )}
    </>
  );
}

function ResultBanner({ result }: { result: Result }) {
  return (
    <div role="status" aria-live="assertive" className={cn("flex items-center gap-3 rounded-card px-5 py-4", TONES[result.result])}>
      <Icon name={result.result === "red" ? "close" : "check"} size={32} />
      <div className="min-w-0">
        {result.name && <p className="title-2 truncate">{result.name}</p>}
        <p className={result.name ? "footnote" : "headline"}>{result.message}</p>
      </div>
    </div>
  );
}

function ScanMode({ serviceId }: { serviceId: string }) {
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const clear = useRef<number | undefined>(undefined);

  const onCode = useCallback(
    async (code: string) => {
      setBusy(true);
      try {
        setResult(await api<Result>(`/services/${serviceId}/scan`, { method: "POST", body: { code } }));
        navigator.vibrate?.(60);
      } catch (e) {
        setResult({ result: "red", message: e instanceof ApiError ? e.message : "Sem conexão. Tente de novo." });
      } finally {
        setBusy(false);
        window.clearTimeout(clear.current);
        clear.current = window.setTimeout(() => setResult(null), 4000);
      }
    },
    [serviceId],
  );

  return (
    <div className="space-y-4">
      <QrScanner onCode={onCode} paused={busy} />
      {result ? <ResultBanner result={result} /> : <p className="footnote text-text-secondary text-center">Aponte para o QR da carteirinha no celular da pessoa.</p>}
    </div>
  );
}

function NameMode({ serviceId }: { serviceId: string }) {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<{ id: string; name: string; present: boolean }[]>([]);
  const [result, setResult] = useState<Result | null>(null);

  const search = useCallback(
    (q: string) =>
      q.trim().length < 2
        ? Promise.resolve(setItems([]))
        : api<{ id: string; name: string; present: boolean }[]>(`/services/${serviceId}/search?q=${encodeURIComponent(q)}`).then(setItems),
    [serviceId],
  );

  useEffect(() => {
    const timer = setTimeout(() => search(query).catch(() => setItems([])), 250);
    return () => clearTimeout(timer);
  }, [query, search]);

  async function mark(id: string) {
    try {
      const r = await api<{ result: "green" | "amber"; name: string }>(`/services/${serviceId}/attendance`, { method: "POST", body: { person_id: id } });
      setResult({ result: r.result, name: r.name, message: r.result === "green" ? "Presença registrada" : "Já estava registrado" });
      await search(query);
    } catch (e) {
      setResult({ result: "red", message: e instanceof ApiError ? e.message : "Não foi possível registrar." });
    }
  }

  return (
    <div className="space-y-4">
      <SearchField value={query} onChange={setQuery} placeholder="Nome ou apelido" label="Buscar pessoa" />
      {result && <ResultBanner result={result} />}
      <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {items.map((p) => (
          <li key={p.id} className="flex min-h-[56px] items-center justify-between gap-3 px-4 py-2">
            <span className="min-w-0 truncate">{p.name}</span>
            {p.present ? (
              <span className="flex items-center gap-1 footnote text-success">
                <Icon name="check" size={18} /> Presente
              </span>
            ) : (
              <Button size="small" onClick={() => mark(p.id)}>
                Registrar
              </Button>
            )}
          </li>
        ))}
        {query.trim().length >= 2 && items.length === 0 && <li className="px-4 py-6 text-center footnote text-text-secondary">Ninguém encontrado. Visitante novo? Peça para ler o QR do &ldquo;Sou visitante&rdquo;.</li>}
      </ul>
    </div>
  );
}

function CountMode({ serviceId }: { serviceId: string }) {
  const [count, setCount] = useState<{ adults: number; children: number; checked_in: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const save = useRef<number | undefined>(undefined);

  useEffect(() => {
    api<{ adults: number; children: number; checked_in: number }>(`/services/${serviceId}/headcount`)
      .then(setCount)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [serviceId]);

  function change(key: "adults" | "children", delta: number) {
    if (!count) return;
    const next = { ...count, [key]: Math.max(0, count[key] + delta) };
    setCount(next);
    window.clearTimeout(save.current);
    // Saves shortly after the last tap; the last value wins.
    save.current = window.setTimeout(() => {
      api(`/services/${serviceId}/headcount`, { method: "PUT", body: { adults: next.adults, children: next.children } })
        .then(() => setError(null))
        .catch(() => setError("Sem conexão: a contagem fica na tela e é salva no próximo toque."));
    }, 600);
  }

  if (!count) return error ? <Notice tone="error" title={error} /> : <Spinner size={24} />;
  return (
    <div className="space-y-4">
      {(["adults", "children"] as const).map((key) => (
        <div key={key} className="flex items-center justify-between rounded-card bg-surface p-4 shadow-card">
          <div>
            <p className="headline">{key === "adults" ? "Adultos" : "Crianças"}</p>
            <p className="title-large tabular-nums" aria-live="polite">
              {count[key]}
            </p>
          </div>
          <div className="flex gap-2">
            <button type="button" aria-label={`Diminuir ${key === "adults" ? "adultos" : "crianças"}`} onClick={() => change(key, -1)} className="grid h-14 w-14 place-items-center rounded-full bg-fill title-2">
              −
            </button>
            <button type="button" aria-label={`Somar ${key === "adults" ? "adulto" : "criança"}`} onClick={() => change(key, 1)} className="grid h-14 w-20 place-items-center rounded-full bg-accent text-on-accent title-2">
              +1
            </button>
          </div>
        </div>
      ))}
      <p className="footnote text-text-secondary text-center">
        Total: {count.adults + count.children} pessoas · {count.checked_in} com check-in
      </p>
      {error && <Notice tone="warning" title={error} />}
    </div>
  );
}
