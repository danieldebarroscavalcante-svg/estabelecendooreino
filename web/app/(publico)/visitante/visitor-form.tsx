"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextArea, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { api, ApiError } from "@/lib/api";
import { digits, formatPhone } from "@/lib/people";

const HOW_FOUND = [
  { value: "convite", label: "Alguém me convidou" },
  { value: "familia", label: "Tenho família na igreja" },
  { value: "redes_sociais", label: "Redes sociais" },
  { value: "youtube", label: "YouTube" },
  { value: "passando", label: "Passei em frente" },
  { value: "evento", label: "Num evento da igreja" },
  { value: "outro", label: "Outro" },
];

export function VisitorForm() {
  const source = useSearchParams().get("origem") === "qr" ? "qr" : "site";
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [howFound, setHowFound] = useState("");
  const [message, setMessage] = useState("");
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/public/visitors", {
        method: "POST",
        body: { full_name: name, phone: digits(phone), email: email || null, how_found: howFound || null, message: message || null, contact_consent: consent, source, website },
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível enviar. Tente de novo.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="mt-8 rounded-card bg-surface p-6 text-center shadow-card" role="status">
        <Icon name="check" size={40} className="mx-auto text-success" />
        <p className="title-2 mt-3">Recebemos seu contato</p>
        <p className="text-text-secondary mt-2">Obrigado, {name.split(" ")[0]}. Em breve alguém da igreja chama você no celular.</p>
        <Link href="/" className="mt-5 inline-block text-accent-text">
          Conhecer a igreja
        </Link>
      </div>
    );
  }

  const phoneOk = [10, 11].includes(digits(phone).length);
  return (
    <form onSubmit={submit} className="mt-8 space-y-4" noValidate>
      <div className="space-y-4 rounded-card bg-surface p-5 shadow-card">
        <TextField label="Nome completo" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required />
        <TextField label="Celular (WhatsApp)" type="tel" inputMode="tel" placeholder="(11) 91234-5678" value={phone} onChange={(e) => setPhone(formatPhone(e.target.value))} autoComplete="tel-national" required />
        <TextField label="E-mail" hint="Opcional" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        <SelectField label="Como conheceu a igreja?" value={howFound} onChange={(e) => setHowFound(e.target.value)}>
          <option value="">Prefiro não dizer</option>
          {HOW_FOUND.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </SelectField>
        <TextArea label="Quer deixar um recado?" hint="Opcional" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={500} />
        {/* Trap for bots: hidden from people and from screen readers. */}
        <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
          <label>
            Site
            <input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
          </label>
        </div>
      </div>
      <CheckField
        label="Autorizo a igreja a me procurar por telefone ou WhatsApp"
        hint="Usamos seus dados só para acolher você. Você pode pedir para não ser mais procurado a qualquer momento."
        checked={consent}
        onChange={(e) => setConsent(e.target.checked)}
        className="px-1"
      />
      <p className="footnote text-text-secondary px-1">
        Veja como cuidamos dos seus dados na{" "}
        <Link href="/privacidade" className="text-accent-text underline-offset-4 hover:underline">
          política de privacidade
        </Link>
        .
      </p>
      {error && <Notice tone="error" title={error} />}
      <Button type="submit" size="large" block loading={busy} disabled={name.trim().length < 3 || !phoneOk || !consent}>
        Enviar
      </Button>
    </form>
  );
}
