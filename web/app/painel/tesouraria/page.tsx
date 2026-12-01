"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { brl, dateBR, formatCpf, parseMoney, type Donation, type Fund, type Offering } from "@/lib/giving";

type Summary = {
  month: string;
  can_see_names: boolean;
  can_edit: boolean;
  can_export: boolean;
  waiting: number | null;
  funds: { fund: string; contributions: string; offerings: string; total: string }[];
  total: string;
};
type Tab = "conferir" | "contribuicoes" | "ofertas" | "fundos";

const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" });
const thisMonth = () => today().slice(0, 7);

/** Treasury: Pix contributions waiting for the statement check, offerings and month totals (F1-30, F1-31). */
export default function TesourariaPage() {
  const [month, setMonth] = useState(thisMonth);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [tab, setTab] = useState<Tab>("conferir");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Summary>(`/giving/summary?month=${month}`)
        .then(setSummary)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [month],
  );
  useEffect(() => {
    load();
  }, [load]);

  const tabs: { value: Tab; label: string }[] = summary?.can_see_names
    ? [
        { value: "conferir", label: `Conferir Pix${summary.waiting ? ` (${summary.waiting})` : ""}` },
        { value: "contribuicoes", label: "Contribuições do mês" },
        { value: "ofertas", label: "Ofertas do culto" },
        ...(summary.can_edit ? [{ value: "fundos" as Tab, label: "Fundos" }] : []),
      ]
    : [];

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="title-large">Tesouraria</h1>
          <p className="text-text-secondary mt-1">Pix direto na chave CNPJ: confira no extrato e confirme. O comprovante sai para o membro.</p>
        </div>
        <TextField label="Mês" type="month" surface="canvas" value={month} max={thisMonth()} onChange={(e) => setMonth(e.target.value || thisMonth())} className="w-44" />
      </div>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!summary ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <section className="mt-6 overflow-x-auto rounded-card bg-surface shadow-card">
            <table className="w-full text-left">
              <thead className="footnote text-text-secondary">
                <tr>
                  <th className="px-4 py-3 font-medium">Fundo</th>
                  <th className="px-4 py-3 font-medium text-right">Contribuições</th>
                  <th className="px-4 py-3 font-medium text-right">Ofertas do culto</th>
                  <th className="px-4 py-3 font-medium text-right">Total</th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {summary.funds.map((f) => (
                  <tr key={f.fund} className="border-t border-separator/70">
                    <td className="px-4 py-3">{f.fund}</td>
                    <td className="px-4 py-3 text-right">{brl(f.contributions)}</td>
                    <td className="px-4 py-3 text-right">{brl(f.offerings)}</td>
                    <td className="px-4 py-3 text-right font-medium">{brl(f.total)}</td>
                  </tr>
                ))}
                <tr className="border-t border-separator/70 font-semibold">
                  <td className="px-4 py-3">Total do mês</td>
                  <td />
                  <td />
                  <td className="px-4 py-3 text-right">{brl(summary.total)}</td>
                </tr>
              </tbody>
            </table>
          </section>
          {!summary.can_see_names && <p className="footnote text-text-secondary mt-2 px-1">Você vê os totais por fundo e mês. Os nomes ficam com a tesouraria e o pastor presidente.</p>}

          {tabs.length > 0 && (
            <div role="tablist" aria-label="Seção da tesouraria" className="-mx-4 mt-6 flex gap-1.5 overflow-x-auto px-4 pb-1">
              {tabs.map((t) => (
                <button
                  key={t.value}
                  type="button"
                  role="tab"
                  aria-selected={tab === t.value}
                  onClick={() => setTab(t.value)}
                  className={cn("min-h-[40px] shrink-0 whitespace-nowrap rounded-full px-4", tab === t.value ? "bg-text text-bg font-semibold" : "bg-fill text-text")}
                >
                  {t.label}
                </button>
              ))}
            </div>
          )}
          <div className="mt-6">
            {tab === "conferir" && summary.can_see_names && <Waiting canEdit={summary.can_edit} onChange={load} />}
            {tab === "contribuicoes" && summary.can_see_names && <MonthDonations month={month} canEdit={summary.can_edit} canExport={summary.can_export} onChange={load} />}
            {tab === "ofertas" && summary.can_see_names && <Offerings month={month} canEdit={summary.can_edit} onChange={load} />}
            {tab === "fundos" && <Funds />}
          </div>
        </>
      )}
    </>
  );
}

function Waiting({ canEdit, onChange }: { canEdit: boolean; onChange: () => Promise<unknown> }) {
  const [items, setItems] = useState<Donation[] | null>(null);
  const [confirming, setConfirming] = useState<Donation | null>(null);
  const load = useCallback(
    () =>
      api<Donation[]>("/giving/donations?status=aguardando")
        .then(setItems)
        .catch(() => setItems([])),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function notFound(d: Donation) {
    if (!window.confirm(`Não achou ${brl(d.amount)} de ${d.person?.name ?? "anônimo"} no extrato?`)) return;
    await api(`/giving/donations/${d.id}/not-found`, { method: "POST" }).catch(() => undefined);
    await Promise.all([load(), onChange()]);
  }

  if (!items) return <Spinner />;
  return (
    <section>
      <p className="text-text-secondary">Pix gerados no app. Procure no extrato do Itaú o valor e o nome; o identificador aparece em alguns bancos.</p>
      <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {items.map((d) => (
          <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <span className="min-w-0">
              <span className="block font-medium">
                {brl(d.amount)} · {d.fund}
              </span>
              <span className="block footnote text-text-secondary">
                {d.person?.name ?? "Anônimo"} · gerado em {dateBR(d.created_at)} · <span className="font-mono">{d.txid}</span>
              </span>
            </span>
            {canEdit && (
              <span className="flex gap-2">
                <Button size="small" onClick={() => setConfirming(d)}>
                  Confirmar
                </Button>
                <Button size="small" variant="plain" onClick={() => notFound(d)}>
                  Não achei
                </Button>
              </span>
            )}
          </li>
        ))}
        {items.length === 0 && <li className="px-4 py-8 text-center text-text-secondary">Nada aguardando conferência.</li>}
      </ul>
      <ConfirmSheet
        donation={confirming}
        onClose={() => setConfirming(null)}
        onDone={async () => {
          setConfirming(null);
          await Promise.all([load(), onChange()]);
        }}
      />
    </section>
  );
}

function ConfirmSheet({ donation, onClose, onDone }: { donation: Donation | null; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [paidOn, setPaidOn] = useState(today);
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <Sheet open={donation !== null} onClose={onClose} title="Confirmar pelo extrato">
      {donation && (
        <div className="space-y-4">
          <p>
            {donation.person?.name ?? "Anônimo"} · {donation.fund} · <strong>{brl(donation.amount)}</strong>
          </p>
          <TextField label="Data do pagamento no extrato" type="date" max={today()} value={paidOn} onChange={(e) => setPaidOn(e.target.value)} />
          <TextField label="Valor que caiu (se for diferente)" inputMode="decimal" placeholder={donation.amount.replace(".", ",")} value={amount} onChange={(e) => setAmount(e.target.value)} />
          {error && <Notice tone="error" title={error} />}
          <Button
            block
            loading={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api(`/giving/donations/${donation.id}/confirm`, { method: "POST", body: { paid_on: paidOn, amount: amount ? parseMoney(amount) : null } });
                setAmount("");
                await onDone();
              } catch (e) {
                setError(e instanceof ApiError ? e.message : "Não foi possível confirmar.");
              } finally {
                setBusy(false);
              }
            }}
          >
            Confirmar e enviar comprovante
          </Button>
        </div>
      )}
    </Sheet>
  );
}

function MonthDonations({ month, canEdit, canExport, onChange }: { month: string; canEdit: boolean; canExport: boolean; onChange: () => Promise<unknown> }) {
  const [items, setItems] = useState<Donation[] | null>(null);
  const [adding, setAdding] = useState(false);
  const load = useCallback(
    () =>
      api<Donation[]>(`/giving/donations?status=confirmada&month=${month}`)
        .then(setItems)
        .catch(() => setItems([])),
    [month],
  );
  useEffect(() => {
    load();
  }, [load]);
  if (!items) return <Spinner />;
  return (
    <section>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-text-secondary">Contribuições confirmadas no mês, pela data do pagamento.</p>
        <span className="flex gap-3">
          {canExport && (
            <a href={`/api/v1/giving/donations.csv?month=${month}`} className="inline-flex items-center gap-1.5 text-accent-text">
              <Icon name="download" size={18} />
              Planilha
            </a>
          )}
          {canEdit && (
            <Button size="small" variant="secondary" onClick={() => setAdding(true)}>
              <Icon name="plus" size={16} />
              Lançar contribuição
            </Button>
          )}
        </span>
      </div>
      <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {items.map((d) => (
          <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <span>
              <span className="block font-medium">
                {d.person?.name ?? "Anônimo"}
                {d.person?.cpf && <span className="ml-2 footnote font-normal text-text-secondary">{formatCpf(d.person.cpf)}</span>}
              </span>
              <span className="block footnote text-text-secondary">
                {d.fund} · {d.method} · {d.paid_on && dateBR(d.paid_on)} · recibo {d.receipt_number}
                {d.source === "manual" && " · lançada pela tesouraria"}
              </span>
            </span>
            <span className="tabular-nums font-medium">{brl(d.amount)}</span>
          </li>
        ))}
        {items.length === 0 && <li className="px-4 py-8 text-center text-text-secondary">Nenhuma contribuição confirmada neste mês.</li>}
      </ul>
      <ManualSheet
        open={adding}
        onClose={() => setAdding(false)}
        onDone={async () => {
          setAdding(false);
          await Promise.all([load(), onChange()]);
        }}
      />
    </section>
  );
}

function useFunds() {
  const [funds, setFunds] = useState<Fund[]>([]);
  useEffect(() => {
    api<Fund[]>("/giving/funds")
      .then((all) => setFunds(all.filter((f) => f.is_active)))
      .catch(() => setFunds([]));
  }, []);
  return funds;
}

function ManualSheet({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => Promise<unknown> }) {
  const funds = useFunds();
  const [query, setQuery] = useState("");
  const [people, setPeople] = useState<{ id: string; name: string; cpf: string | null }[]>([]);
  const [person, setPerson] = useState<{ id: string; name: string } | null>(null);
  const [fundId, setFundId] = useState("");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("dinheiro");
  const [paidOn, setPaidOn] = useState(today);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || query.trim().length < 2) return;
    const timer = setTimeout(() => {
      api<{ id: string; name: string; cpf: string | null }[]>(`/giving/people?q=${encodeURIComponent(query)}`)
        .then(setPeople)
        .catch(() => setPeople([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, open]);

  const chosenFund = fundId || funds[0]?.id || "";
  return (
    <Sheet open={open} onClose={onClose} title="Lançar contribuição">
      <div className="space-y-4">
        <p className="footnote text-text-secondary">Para o que chegou fora do app: envelope com nome, Pix direto na chave, transferência. Sem pessoa, fica anônima.</p>
        {person ? (
          <div className="flex items-center justify-between rounded-control bg-fill px-4 py-3">
            <span>{person.name}</span>
            <Button size="small" variant="plain" onClick={() => setPerson(null)}>
              Trocar
            </Button>
          </div>
        ) : (
          <>
            <SearchField value={query} onChange={setQuery} placeholder="Nome ou CPF (opcional)" label="Contribuinte" />
            <ul className="divide-y divide-separator/70">
              {(query.trim().length < 2 ? [] : people).map((p) => (
                <li key={p.id}>
                  <button type="button" className="flex min-h-[48px] w-full items-center justify-between py-2 text-left" onClick={() => setPerson(p)}>
                    <span>{p.name}</span>
                    <span className="footnote text-text-secondary">{formatCpf(p.cpf)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        <SelectField label="Fundo" value={chosenFund} onChange={(e) => setFundId(e.target.value)}>
          {funds.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </SelectField>
        <div className="grid grid-cols-2 gap-3">
          <TextField label="Valor (R$)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} />
          <SelectField label="Forma" value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="dinheiro">Dinheiro</option>
            <option value="pix">Pix</option>
            <option value="transferencia">Transferência</option>
          </SelectField>
        </div>
        <TextField label="Data" type="date" max={today()} value={paidOn} onChange={(e) => setPaidOn(e.target.value)} />
        {error && <Notice tone="error" title={error} />}
        <Button
          block
          disabled={!chosenFund || !parseMoney(amount)}
          onClick={async () => {
            setError(null);
            try {
              await api("/giving/donations", { method: "POST", body: { person_id: person?.id ?? null, fund_id: chosenFund, amount: parseMoney(amount), method, paid_on: paidOn } });
              setAmount("");
              setPerson(null);
              setQuery("");
              await onDone();
            } catch (e) {
              setError(e instanceof ApiError ? e.message : "Não foi possível lançar.");
            }
          }}
        >
          Lançar
        </Button>
      </div>
    </Sheet>
  );
}

function Offerings({ month, canEdit, onChange }: { month: string; canEdit: boolean; onChange: () => Promise<unknown> }) {
  const funds = useFunds();
  const [items, setItems] = useState<Offering[] | null>(null);
  const [services, setServices] = useState<{ id: string; name: string; starts_at: string }[]>([]);
  const [form, setForm] = useState({ received_on: today(), service_id: "", fund_id: "", method: "dinheiro", amount: "", counted_by: "" });
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Offering[]>(`/giving/offerings?month=${month}`)
        .then(setItems)
        .catch(() => setItems([])),
    [month],
  );
  useEffect(() => {
    load();
    if (canEdit)
      api<{ id: string; name: string; starts_at: string }[]>("/giving/services")
        .then(setServices)
        .catch(() => setServices([]));
  }, [load, canEdit]);

  const fundId = form.fund_id || funds.find((f) => f.name === "Oferta")?.id || funds[0]?.id || "";
  async function save() {
    setError(null);
    try {
      await api("/giving/offerings", { method: "POST", body: { ...form, fund_id: fundId, service_id: form.service_id || null, amount: parseMoney(form.amount), counted_by: form.counted_by || null } });
      setForm((f) => ({ ...f, amount: "", counted_by: "" }));
      await Promise.all([load(), onChange()]);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível lançar.");
    }
  }

  return (
    <section className="grid gap-6 lg:grid-cols-[360px_1fr]">
      {canEdit && (
        <div className="space-y-3 rounded-card bg-surface p-5 shadow-card">
          <h2 className="title-3">Lançar oferta do culto</h2>
          <SelectField
            label="Culto"
            value={form.service_id}
            onChange={(e) => {
              const s = services.find((x) => x.id === e.target.value);
              setForm({ ...form, service_id: e.target.value, received_on: s ? new Date(s.starts_at).toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" }) : form.received_on });
            }}
          >
            <option value="">Sem culto (outra data)</option>
            {services.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} · {new Date(s.starts_at).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" })}
              </option>
            ))}
          </SelectField>
          <TextField label="Data" type="date" max={today()} value={form.received_on} onChange={(e) => setForm({ ...form, received_on: e.target.value })} />
          <SelectField label="Fundo" value={fundId} onChange={(e) => setForm({ ...form, fund_id: e.target.value })}>
            {funds.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </SelectField>
          <div className="grid grid-cols-2 gap-3">
            <SelectField label="Forma" value={form.method} onChange={(e) => setForm({ ...form, method: e.target.value })}>
              <option value="dinheiro">Dinheiro</option>
              <option value="pix">Pix</option>
            </SelectField>
            <TextField label="Valor (R$)" inputMode="decimal" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
          </div>
          <TextField label="Quem contou" hint="Opcional. Ex.: Ana e Bia" value={form.counted_by} onChange={(e) => setForm({ ...form, counted_by: e.target.value })} />
          {error && <Notice tone="error" title={error} />}
          <Button block disabled={!fundId || !parseMoney(form.amount)} onClick={save}>
            Lançar
          </Button>
        </div>
      )}
      <ul className="divide-y divide-separator/70 self-start rounded-card bg-surface shadow-card">
        {(items ?? []).map((o) => (
          <li key={o.id} className="flex items-center justify-between gap-3 px-4 py-3">
            <span>
              <span className="block font-medium">
                {o.fund} · {o.method}
              </span>
              <span className="block footnote text-text-secondary">
                {dateBR(o.received_on)}
                {o.service && ` · ${o.service.name}`}
                {o.counted_by && ` · contado por ${o.counted_by}`}
              </span>
            </span>
            <span className="flex items-center gap-2">
              <span className="tabular-nums font-medium">{brl(o.amount)}</span>
              {canEdit && (
                <Button
                  size="small"
                  variant="plain"
                  className="text-danger"
                  aria-label={`Apagar lançamento de ${brl(o.amount)}`}
                  onClick={async () => {
                    if (!window.confirm("Apagar este lançamento?")) return;
                    await api(`/giving/offerings/${o.id}`, { method: "DELETE" }).catch(() => undefined);
                    await Promise.all([load(), onChange()]);
                  }}
                >
                  <Icon name="close" size={16} />
                </Button>
              )}
            </span>
          </li>
        ))}
        {items && items.length === 0 && <li className="px-4 py-8 text-center text-text-secondary">Nenhuma oferta lançada neste mês.</li>}
      </ul>
    </section>
  );
}

function Funds() {
  const [funds, setFunds] = useState<Fund[]>([]);
  const [name, setName] = useState("");
  const load = useCallback(
    () =>
      api<Fund[]>("/giving/funds")
        .then(setFunds)
        .catch(() => setFunds([])),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);
  return (
    <section className="max-w-lg rounded-card bg-surface p-5 shadow-card">
      <h2 className="title-3">Fundos</h2>
      <p className="footnote text-text-secondary mt-1">Para onde vai cada contribuição. Desligue um fundo para tirá-lo do app; o histórico continua.</p>
      <ul className="mt-3 divide-y divide-separator/70">
        {funds.map((f) => (
          <li key={f.id} className="flex min-h-[48px] items-center justify-between">
            <span className={f.is_active ? undefined : "text-text-secondary line-through"}>{f.name}</span>
            <Toggle label={`${f.name}: ativo`} checked={f.is_active} onChange={(v) => api(`/giving/funds/${f.id}`, { method: "PATCH", body: { is_active: v } }).then(load)} />
          </li>
        ))}
      </ul>
      <div className="mt-3 flex items-end gap-3">
        <TextField label="Novo fundo" value={name} onChange={(e) => setName(e.target.value)} className="flex-1" />
        <Button
          variant="secondary"
          disabled={name.trim().length < 2}
          onClick={async () => {
            await api("/giving/funds", { method: "POST", body: { name } }).catch(() => undefined);
            setName("");
            await load();
          }}
        >
          Adicionar
        </Button>
      </div>
    </section>
  );
}
