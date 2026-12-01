"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { eventWhen, type PublicEvent, type PublicOrder } from "@/lib/events";
import { formatPhone } from "@/lib/people";
import { time } from "@/lib/services";

type Person = { name: string; age_group: string; priority: boolean; accessibility_need: string };

const EMPTY: Person = { name: "", age_group: "adulto", priority: false, accessibility_need: "" };

export function EventPage() {
  const { slug } = useParams<{ slug: string }>();
  const lista = useSearchParams().get("lista");
  const [event, setEvent] = useState<PublicEvent | null>(null);
  const [missing, setMissing] = useState(false);

  const load = useCallback(
    () =>
      api<PublicEvent>(`/public/events/${slug}${lista ? `?lista=${encodeURIComponent(lista)}` : ""}`)
        .then(setEvent)
        .catch(() => setMissing(true)),
    [slug, lista],
  );
  useEffect(() => {
    load();
  }, [load]);

  if (missing) {
    return (
      <div className="rounded-card bg-surface p-6 text-center shadow-card">
        <p className="title-2">Evento não encontrado</p>
        <p className="text-text-secondary mt-2">Confira o link que você recebeu.</p>
      </div>
    );
  }
  if (!event) {
    return (
      <div className="grid place-items-center py-16 text-text-secondary">
        <Spinner size={28} />
      </div>
    );
  }

  const open = event.status === "open";
  const soldOut = open && event.available <= 0;
  return (
    <>
      <header className="text-center">
        <h1 className="title-1">{event.title}</h1>
        {event.subtitle && <p className="text-text-secondary mt-1">{event.subtitle}</p>}
        <p className="headline mt-4">{eventWhen(event.starts_at)}</p>
        {event.doors_open_at && <p className="footnote text-text-secondary">Portas abrem às {time(event.doors_open_at)}</p>}
        {(event.venue_name || event.venue_address) && (
          <p className="footnote text-text-secondary mt-2">{[event.venue_name, event.venue_address].filter(Boolean).join(" · ")}</p>
        )}
      </header>
      {event.description && <p className="mt-6 whitespace-pre-line">{event.description}</p>}

      <section className="mt-8" aria-labelledby="inscricao">
        <h2 id="inscricao" className="title-2 px-1">
          Inscrição
        </h2>
        {event.invite && (
          <Notice tone="success" title={`${event.invite.name.split(" ")[0]}, guardamos ${event.invite.quantity} lugar(es) para você`} className="mt-3">
            Faça a inscrição até {new Date(event.invite.hold_until).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}.
          </Notice>
        )}
        {event.status === "published" && <StatusCard title="Inscrições em breve" text="Volte mais perto da data para garantir seu lugar." />}
        {(event.status === "closed" || event.status === "finished") && <StatusCard title="Inscrições encerradas" text="Obrigado pelo interesse!" />}
        {open && !soldOut && (
          <>
            <p className="footnote text-text-secondary mt-1 px-1">
              Entrada gratuita mediante inscrição. {event.available} {event.available === 1 ? "vaga" : "vagas"}.
            </p>
            <RegistrationForm event={event} lista={lista} />
          </>
        )}
        {soldOut && <WaitlistForm event={event} />}
      </section>

      {open && <ResendForm slug={event.slug} />}
    </>
  );
}

function StatusCard({ title, text }: { title: string; text: string }) {
  return (
    <div className="mt-3 rounded-card bg-surface p-6 text-center shadow-card">
      <p className="headline">{title}</p>
      <p className="text-text-secondary mt-1">{text}</p>
    </div>
  );
}

function Honeypot({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
      <label>
        Site
        <input tabIndex={-1} autoComplete="off" value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
    </div>
  );
}

function Consent({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <>
      <CheckField label="Li e aceito o termo de uso e a política de privacidade" checked={checked} onChange={(e) => onChange(e.target.checked)} className="px-1" />
      <p className="footnote text-text-secondary px-1">
        Usamos os dados para a inscrição e a entrada no evento. Você e as pessoas inscritas entram no cadastro da igreja como visitantes.{" "}
        <Link href="/privacidade" className="text-accent-text underline-offset-4 hover:underline">
          Política de privacidade
        </Link>
        .
      </p>
    </>
  );
}

function RegistrationForm({ event, lista }: { event: PublicEvent; lista: string | null }) {
  const router = useRouter();
  const [buyerName, setBuyerName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [people, setPeople] = useState<Person[]>([{ ...EMPTY }]);
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const max = Math.min(event.max_tickets_per_order, event.invite?.quantity ?? event.available);

  function update(i: number, patch: Partial<Person>) {
    setPeople((list) => list.map((p, n) => (n === i ? { ...p, ...patch } : p)));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const order = await api<PublicOrder>(`/public/events/${event.slug}/orders`, {
        method: "POST",
        body: {
          buyer_name: buyerName,
          buyer_email: email,
          buyer_phone: phone || null,
          attendees: people.map((p) => ({ name: p.name, age_group: p.age_group, priority: p.priority, accessibility_need: p.accessibility_need || null })),
          consent,
          website,
          waitlist_token: lista,
        },
      });
      router.push(`/ingresso/${order.token}?novo=1`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível concluir a inscrição. Tente de novo.");
      setBusy(false);
    }
  }

  const ready = buyerName.trim().length >= 2 && email.includes("@") && people.every((p) => p.name.trim().length >= 2) && consent;
  return (
    <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
      <div className="space-y-4 rounded-card bg-surface p-5 shadow-card">
        <p className="headline">Responsável pela inscrição</p>
        <TextField
          label="Nome completo"
          value={buyerName}
          onChange={(e) => {
            const value = e.target.value;
            if (people[0].name === buyerName) update(0, { name: value });
            setBuyerName(value);
          }}
          autoComplete="name"
        />
        <TextField label="E-mail" hint="O ingresso chega aqui" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        <TextField label="Celular" hint="Opcional" type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(formatPhone(e.target.value))} autoComplete="tel-national" />
        <Honeypot value={website} onChange={setWebsite} />
      </div>

      {people.map((person, i) => (
        <fieldset key={i} className="space-y-3 rounded-card bg-surface p-5 shadow-card">
          <div className="flex items-center justify-between">
            <legend className="headline">Pessoa {i + 1}</legend>
            {people.length > 1 && (
              <Button type="button" size="small" variant="plain" className="text-danger" onClick={() => setPeople((list) => list.filter((_, n) => n !== i))}>
                Remover
              </Button>
            )}
          </div>
          <TextField label="Nome" value={person.name} onChange={(e) => update(i, { name: e.target.value })} />
          <SelectField label="Faixa etária" value={person.age_group} onChange={(e) => update(i, { age_group: e.target.value })}>
            <option value="adulto">Adulto</option>
            <option value="crianca">Criança</option>
            <option value="idoso">Idoso</option>
          </SelectField>
          <CheckField label="Precisa de atendimento prioritário" hint="Pessoa com deficiência, idosa, gestante ou com criança de colo." checked={person.priority} onChange={(e) => update(i, { priority: e.target.checked })} />
          {person.priority && <TextField label="Qual necessidade?" hint="Opcional. Ex.: cadeirante" value={person.accessibility_need} onChange={(e) => update(i, { accessibility_need: e.target.value })} />}
        </fieldset>
      ))}
      {people.length < max && (
        <Button type="button" variant="secondary" block onClick={() => setPeople((list) => [...list, { ...EMPTY }])}>
          <Icon name="plus" size={18} />
          Adicionar pessoa da família
        </Button>
      )}
      <p className="footnote text-text-secondary px-1">Até {max} pessoas por inscrição. Cada pessoa recebe o próprio QR Code.</p>

      <Consent checked={consent} onChange={setConsent} />
      {error && <Notice tone="error" title={error} />}
      <Button type="submit" size="large" block loading={busy} disabled={!ready}>
        Confirmar inscrição
      </Button>
    </form>
  );
}

function WaitlistForm({ event }: { event: PublicEvent }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<{ position: number; already: boolean } | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setDone(await api<{ position: number; already: boolean }>(`/public/events/${event.slug}/waitlist`, { method: "POST", body: { name, email, phone: phone || null, quantity, consent, website } }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível concluir. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="mt-3 rounded-card bg-surface p-6 text-center shadow-card" role="status">
        <Icon name="check" size={40} className="mx-auto text-success" />
        <p className="title-2 mt-3">{done.already ? "Você já está na lista" : "Você entrou na lista de espera"}</p>
        <p className="text-text-secondary mt-2">
          Você é o {done.position}º da fila. Se abrir vaga, mandamos um e-mail com um link. A vaga fica guardada por 24 horas.
        </p>
      </div>
    );
  }
  return (
    <form onSubmit={submit} className="mt-3 space-y-4" noValidate>
      <Notice tone="warning" title="Inscrições esgotadas">
        Entre na lista de espera: quando alguém cancelar, chamamos a próxima pessoa por e-mail.
        {event.waitlist_waiting > 0 && ` Há ${event.waitlist_waiting} na fila.`}
      </Notice>
      <div className="space-y-4 rounded-card bg-surface p-5 shadow-card">
        <TextField label="Nome completo" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
        <TextField label="E-mail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        <TextField label="Celular" hint="Opcional" type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(formatPhone(e.target.value))} />
        <SelectField label="Quantas pessoas?" value={quantity} onChange={(e) => setQuantity(Number(e.target.value))}>
          {Array.from({ length: event.max_tickets_per_order }, (_, i) => i + 1).map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </SelectField>
        <Honeypot value={website} onChange={setWebsite} />
      </div>
      <Consent checked={consent} onChange={setConsent} />
      {error && <Notice tone="error" title={error} />}
      <Button type="submit" size="large" block loading={busy} disabled={name.trim().length < 2 || !email.includes("@") || !consent}>
        Entrar na lista de espera
      </Button>
    </form>
  );
}

function ResendForm({ slug }: { slug: string }) {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api<{ detail: string }>(`/public/events/${slug}/resend`, { method: "POST", body: { email } });
      setMessage(r.detail);
    } catch (err) {
      setMessage(err instanceof ApiError ? err.message : "Não foi possível enviar agora.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mt-10 rounded-card bg-surface p-5 shadow-card" aria-labelledby="reenviar">
      <h2 id="reenviar" className="headline">
        Já se inscreveu?
      </h2>
      <p className="footnote text-text-secondary mt-1">Reenviamos o ingresso para o e-mail da inscrição. Por ele você também cancela, se não puder ir.</p>
      <form onSubmit={submit} className="mt-3 flex items-end gap-3">
        <TextField label="E-mail da inscrição" type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="flex-1" />
        <Button type="submit" variant="secondary" loading={busy} disabled={!email.includes("@")}>
          Reenviar
        </Button>
      </form>
      {message && <p className="footnote mt-3">{message}</p>}
    </section>
  );
}
