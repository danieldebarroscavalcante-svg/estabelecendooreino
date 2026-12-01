"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { LargeTitle } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { brl, dateBR, parseMoney, type Donation, type Fund } from "@/lib/giving";

type Data = { funds: Fund[]; items: Donation[]; year_total: string };

const QUICK = ["50", "100", "200", "500"];

/** Tithe and offering by Pix, straight to the church's CNPJ key (F1-30, ADR 0011). */
export default function ContribuirPage() {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fundId, setFundId] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<Donation | null>(null);

  const load = useCallback(
    () =>
      api<Data>("/me/giving")
        .then((d) => {
          setData(d);
          setFundId((current) => current || d.funds[0]?.id || "");
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function give() {
    setBusy(true);
    setError(null);
    try {
      const donation = await api<Donation>("/me/giving", { method: "POST", body: { fund_id: fundId, amount: parseMoney(amount) } });
      setOpen(donation);
      setAmount("");
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível gerar o Pix.");
    } finally {
      setBusy(false);
    }
  }

  const value = Number(parseMoney(amount) || 0);
  return (
    <main className="mx-auto max-w-xl px-4 pb-10">
      <LargeTitle subtitle="Pix direto na conta da igreja, sem taxa de intermediário.">Contribuir</LargeTitle>
      {error && <Notice tone="error" title={error} className="mt-4" />}
      {!data ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <section className="mt-4 space-y-4 rounded-card bg-surface p-5 shadow-card">
            <SelectField label="Para" value={fundId} onChange={(e) => setFundId(e.target.value)}>
              {data.funds.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </SelectField>
            {data.funds.find((f) => f.id === fundId)?.description && <p className="footnote text-text-secondary -mt-2 px-1">{data.funds.find((f) => f.id === fundId)?.description}</p>}
            <TextField label="Valor (R$)" inputMode="decimal" placeholder="0,00" value={amount} onChange={(e) => setAmount(e.target.value)} />
            <div className="flex flex-wrap gap-2">
              {QUICK.map((q) => (
                <button key={q} type="button" onClick={() => setAmount(q)} className={cn("min-h-[40px] rounded-full px-4", amount === q ? "bg-accent text-on-accent" : "bg-fill")}>
                  {brl(q)}
                </button>
              ))}
            </div>
            <Button size="large" block loading={busy} disabled={!fundId || value < 1} onClick={give}>
              Gerar Pix
            </Button>
            <p className="footnote text-text-secondary">O Pix cai direto na conta da igreja (CNPJ 32.075.447/0001-16). A tesouraria confere no extrato e você recebe o comprovante por e-mail.</p>
          </section>

          <section className="mt-8">
            <div className="flex items-baseline justify-between px-1">
              <h2 className="title-3">Minhas contribuições</h2>
              <span className="footnote text-text-secondary">Confirmado em {new Date().getFullYear()}: {brl(data.year_total)}</span>
            </div>
            {data.items.length === 0 ? (
              <p className="mt-3 px-1 text-text-secondary">Nenhuma contribuição pelo app ainda.</p>
            ) : (
              <ul className="mt-3 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
                {data.items.map((d) => (
                  <li key={d.id}>
                    {d.status === "aguardando" ? (
                      <button type="button" onClick={() => api<Donation>(`/me/giving/${d.id}`).then(setOpen)} className="flex min-h-[60px] w-full items-center justify-between gap-3 px-4 py-2 text-left">
                        <Row d={d} />
                      </button>
                    ) : d.status === "confirmada" ? (
                      <Link href={`/app/contribuir/${d.id}`} className="flex min-h-[60px] items-center justify-between gap-3 px-4 py-2">
                        <Row d={d} />
                      </Link>
                    ) : (
                      <div className="flex min-h-[60px] items-center justify-between gap-3 px-4 py-2">
                        <Row d={d} />
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
      <PixSheet donation={open} onClose={() => setOpen(null)} onCancelled={load} />
    </main>
  );
}

function Row({ d }: { d: Donation }) {
  return (
    <>
      <span className="min-w-0">
        <span className="block font-medium">
          {d.fund} · {brl(d.amount)}
        </span>
        <span className="block footnote text-text-secondary">
          {d.paid_on ? `Pago em ${dateBR(d.paid_on)}` : `Gerado em ${dateBR(d.created_at)}`}
          {d.receipt_number && ` · Recibo ${d.receipt_number}`}
        </span>
      </span>
      <span
        className={cn(
          "shrink-0 rounded-full px-2.5 py-1 footnote",
          d.status === "confirmada" ? "bg-success/15 text-success" : d.status === "nao_encontrada" ? "bg-danger/15 text-danger" : "bg-fill",
        )}
      >
        {d.status_label}
      </span>
    </>
  );
}

function PixSheet({ donation, onClose, onCancelled }: { donation: Donation | null; onClose: () => void; onCancelled: () => Promise<unknown> }) {
  const [copied, setCopied] = useState(false);
  return (
    <Sheet open={donation !== null} onClose={onClose} title="Pague no app do seu banco">
      {donation?.pix && (
        <div className="space-y-4 text-center">
          <p className="title-2">
            {donation.fund} · {brl(donation.amount)}
          </p>
          {/* White behind the QR in both themes, so any bank app reads it. */}
          <div className="mx-auto w-fit rounded-control bg-white p-3">
            {/* eslint-disable-next-line @next/next/no-img-element -- inline SVG data from the API */}
            <img src={donation.pix.qr_image} alt="QR Code do Pix" className="h-56 w-56" />
          </div>
          <Button
            block
            variant="secondary"
            onClick={async () => {
              await navigator.clipboard.writeText(donation.pix!.copy_paste).catch(() => undefined);
              setCopied(true);
              setTimeout(() => setCopied(false), 2500);
            }}
          >
            <Icon name={copied ? "check" : "list"} size={18} />
            {copied ? "Código copiado" : "Copiar código Pix (copia e cola)"}
          </Button>
          <ol className="space-y-1 text-left footnote text-text-secondary">
            <li>1. Abra o app do seu banco e escolha Pix → Ler QR Code ou Pix Copia e Cola.</li>
            <li>2. Confira o valor e o recebedor (Estabelecendo o Reino) e confirme.</li>
            <li>3. A tesouraria confere no extrato e você recebe o comprovante por e-mail.</li>
          </ol>
          <p className="footnote text-text-secondary">
            Identificador: <span className="font-mono">{donation.txid}</span>
          </p>
          <Button
            variant="plain"
            className="text-danger"
            onClick={async () => {
              if (!window.confirm("Não vai pagar este Pix? Ele sai da lista da tesouraria.")) return;
              await api(`/me/giving/${donation.id}/cancel`, { method: "POST" }).catch(() => undefined);
              await onCancelled();
              onClose();
            }}
          >
            Não vou pagar este Pix
          </Button>
        </div>
      )}
    </Sheet>
  );
}
