"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { FamilyManager } from "@/components/people/family-manager";
import { Button, buttonClass } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { LargeTitle } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { digits, formatCep, formatPhone, GENDERS, type PersonDetail } from "@/lib/people";

type Step = "dados" | "familia" | "pronto";

/** Signup campaign (F1-10): the essentials first, then the family, in under 3 minutes. */
export default function CompletarPage() {
  const [person, setPerson] = useState<PersonDetail | null>(null);
  const [step, setStep] = useState<Step>("dados");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<PersonDetail>("/me/profile")
      .then(setPerson)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, []);

  return (
    <main className="mx-auto max-w-xl px-4 pb-10">
      <ol className="flex gap-2 pt-6" aria-label="Etapas do cadastro">
        {(["dados", "familia", "pronto"] as Step[]).map((s, i) => (
          <li key={s} className={`h-1.5 flex-1 rounded-full ${["dados", "familia", "pronto"].indexOf(step) >= i ? "bg-accent" : "bg-fill"}`} aria-current={step === s ? "step" : undefined}>
            <span className="sr-only">Etapa {i + 1}</span>
          </li>
        ))}
      </ol>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!person ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : step === "dados" ? (
        <>
          <LargeTitle subtitle="Só o essencial. O resto você completa depois em Eu → Meus dados.">Seus dados</LargeTitle>
          <Essentials person={person} onDone={(p) => { setPerson(p); setStep("familia"); }} />
        </>
      ) : step === "familia" ? (
        <>
          <LargeTitle subtitle="Cadastre cônjuge e filhos. Se não tiver ninguém para cadastrar agora, é só concluir.">Sua família</LargeTitle>
          <FamilyManager />
          <Button size="large" block className="mt-8" onClick={() => setStep("pronto")}>
            Concluir cadastro
          </Button>
        </>
      ) : (
        <div className="mt-10 rounded-card bg-surface p-6 text-center shadow-card" role="status">
          <Icon name="check" size={44} className="mx-auto text-success" />
          <p className="title-2 mt-3">Cadastro enviado</p>
          <p className="text-text-secondary mt-2">Obrigado, {person.full_name.split(" ")[0]}. A secretaria confere seus dados nos próximos dias.</p>
          <Link href="/app" className={buttonClass("primary", "large", true) + " mt-6"}>
            Ir para o app
          </Link>
        </div>
      )}
    </main>
  );
}

function Essentials({ person, onDone }: { person: PersonDetail; onDone: (person: PersonDetail) => void }) {
  const [phone, setPhone] = useState(formatPhone(person.phone));
  const [birth, setBirth] = useState(person.birth_date ?? "");
  const [gender, setGender] = useState(person.gender ?? "");
  const [cep, setCep] = useState(formatCep(person.cep));
  const [address, setAddress] = useState({ street: person.street ?? "", district: person.district ?? "", city: person.city ?? "", state: person.state ?? "" });
  const [number, setNumber] = useState(person.number ?? "");
  const [complement, setComplement] = useState(person.complement ?? "");
  const [cepMissing, setCepMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function changeCep(raw: string) {
    const value = formatCep(raw);
    setCep(value);
    setCepMissing(false);
    if (digits(value).length !== 8) return;
    try {
      const found = await api<{ street: string; district: string; city: string; state: string }>(`/people/cep/${digits(value)}`);
      setAddress(found);
    } catch {
      setCepMissing(true);
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = {
        phone: digits(phone) || null,
        birth_date: birth || null,
        gender: gender || null,
        cep: digits(cep) || null,
        street: address.street || null,
        district: address.district || null,
        city: address.city || null,
        state: address.state || null,
        number: number || null,
        complement: complement || null,
      };
      onDone(await api<PersonDetail>("/me/profile", { method: "PATCH", body }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setBusy(false);
    }
  }

  const ready = [10, 11].includes(digits(phone).length) && birth !== "";
  const manual = cepMissing || address.street !== "";
  return (
    <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
      <div className="grid gap-4 rounded-card bg-surface p-5 shadow-card">
        <TextField label="Celular (WhatsApp)" type="tel" inputMode="tel" placeholder="(11) 91234-5678" value={phone} onChange={(e) => setPhone(formatPhone(e.target.value))} autoComplete="tel-national" />
        <div className="grid grid-cols-2 gap-3">
          <TextField label="Nascimento" type="date" value={birth} onChange={(e) => setBirth(e.target.value)} autoComplete="bday" />
          <SelectField label="Gênero" value={gender} onChange={(e) => setGender(e.target.value)}>
            <option value="">Não informar</option>
            {GENDERS.map((g) => (
              <option key={g.value} value={g.value}>
                {g.label}
              </option>
            ))}
          </SelectField>
        </div>
      </div>
      <div className="grid gap-4 rounded-card bg-surface p-5 shadow-card">
        <TextField label="CEP" inputMode="numeric" value={cep} onChange={(e) => changeCep(e.target.value)} hint={cepMissing ? "CEP não encontrado. Preencha abaixo." : "O endereço é preenchido pelo CEP"} autoComplete="postal-code" />
        {manual && (
          <>
            <TextField label="Rua" value={address.street} onChange={(e) => setAddress({ ...address, street: e.target.value })} autoComplete="address-line1" />
            <div className="grid grid-cols-2 gap-3">
              <TextField label="Bairro" value={address.district} onChange={(e) => setAddress({ ...address, district: e.target.value })} />
              <TextField label="Cidade" value={address.city} onChange={(e) => setAddress({ ...address, city: e.target.value })} autoComplete="address-level2" />
            </div>
          </>
        )}
        <div className="grid grid-cols-2 gap-3">
          <TextField label="Número" value={number} onChange={(e) => setNumber(e.target.value)} />
          <TextField label="Complemento" value={complement} onChange={(e) => setComplement(e.target.value)} autoComplete="address-line2" />
        </div>
      </div>
      {error && <Notice tone="error" title={error} />}
      <Button type="submit" size="large" block loading={busy} disabled={!ready}>
        Continuar
      </Button>
    </form>
  );
}
