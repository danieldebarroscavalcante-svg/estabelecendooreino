"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { CellMap } from "@/components/cells/cell-map";
import { Button } from "@/components/ui/button";
import { CheckField, TextArea, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import type { PublicCell } from "@/lib/cells";
import { digits, formatPhone } from "@/lib/people";

/** Public map of the groups (F1-20, F1-22): an approximate point, day and time. The address comes after the leader accepts. */
export function PublicCells() {
  const [data, setData] = useState<{ label: string; items: PublicCell[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<PublicCell | null>(null);

  useEffect(() => {
    api<{ label: string; items: PublicCell[] }>("/public/cells")
      .then(setData)
      .catch(() => setError("Não foi possível carregar os grupos."));
  }, []);

  const label = data?.label ?? "MER HOME";
  const points = (data?.items ?? []).filter((c) => c.latitude !== null).map((c) => ({ id: c.id, latitude: c.latitude!, longitude: c.longitude!, label: `${c.name} · ${c.meeting}` }));

  return (
    <>
      <h1 className="title-1 text-center">Encontre um {label}</h1>
      <p className="text-text-secondary text-center mt-2">Grupos que se reúnem nas casas durante a semana para louvor, Palavra e amizade. Escolha um perto de você.</p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!data ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <div className="mt-6">
            <CellMap points={points} onSelect={(id) => setChosen(data.items.find((c) => c.id === id) ?? null)} className="h-72" />
            <p className="footnote text-text-secondary mt-2 px-1">Os pontos são aproximados. O endereço é enviado depois que o líder aceita seu pedido.</p>
          </div>
          <ul className="mt-6 space-y-3">
            {data.items.map((c) => (
              <li key={c.id}>
                <button type="button" onClick={() => setChosen(c)} className="flex w-full items-center gap-3 rounded-card bg-surface p-4 text-left shadow-card hover:bg-fill/60">
                  <Icon name="home" className="shrink-0 text-accent-text" />
                  <span className="min-w-0 flex-1">
                    <span className="block headline">{c.name}</span>
                    <span className="block footnote text-text-secondary">
                      {c.meeting}
                      {c.district && ` · ${c.district}`}
                    </span>
                  </span>
                  <Icon name="chevron" size={18} className="text-text-secondary/70" />
                </button>
              </li>
            ))}
            {data.items.length === 0 && <li className="rounded-card bg-surface p-6 text-center text-text-secondary shadow-card">Os grupos ainda estão sendo cadastrados. Volte em breve!</li>}
          </ul>
        </>
      )}
      <JoinSheet cell={chosen} label={label} onClose={() => setChosen(null)} />
    </>
  );
}

function JoinSheet({ cell, label, onClose }: { cell: PublicCell | null; label: string; onClose: () => void }) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  function close() {
    setDone(false);
    setError(null);
    onClose();
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!cell) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/public/cells/${cell.id}/join`, {
        method: "POST",
        body: { full_name: name, phone: digits(phone), email: email || null, message: message || null, contact_consent: consent, website },
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível enviar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={!!cell} onClose={close} title={cell ? cell.name : label}>
      {cell && done ? (
        <div className="py-4 text-center" role="status">
          <Icon name="check" size={40} className="mx-auto text-success" />
          <p className="title-2 mt-3">Pedido enviado</p>
          <p className="text-text-secondary mt-2">O líder vai falar com você pelo celular. {email ? "O endereço chega no seu e-mail quando ele aceitar." : ""}</p>
        </div>
      ) : cell ? (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <p className="text-text-secondary">
            {cell.meeting}
            {cell.district && ` · ${cell.district}`}
          </p>
          <TextField label="Nome completo" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
          <TextField label="Celular (WhatsApp)" type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(formatPhone(e.target.value))} autoComplete="tel-national" />
          <TextField label="E-mail" hint="Opcional. Para receber o endereço" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
          <TextArea label="Quer contar algo ao líder?" hint="Opcional" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={500} />
          <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
            <label>
              Site
              <input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
            </label>
          </div>
          <CheckField label="Autorizo o líder e a igreja a me procurarem por telefone ou WhatsApp" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          <p className="footnote text-text-secondary">
            Veja a{" "}
            <Link href="/privacidade" className="text-accent-text underline-offset-4 hover:underline">
              política de privacidade
            </Link>
            .
          </p>
          {error && <Notice tone="error" title={error} />}
          <Button type="submit" block size="large" loading={busy} disabled={name.trim().length < 3 || ![10, 11].includes(digits(phone).length) || !consent}>
            Quero participar
          </Button>
        </form>
      ) : null}
    </Sheet>
  );
}
