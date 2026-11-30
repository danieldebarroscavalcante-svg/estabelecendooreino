"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { api, ApiError } from "@/lib/api";
import { digits, formatCep, formatCpf, formatPhone, GENDERS, isValidCpf, MARITAL, UFS, type CustomField, type PersonDetail, type Status } from "@/lib/people";

type Values = Record<string, string>;

const TEXT_KEYS = ["full_name", "social_name", "nickname", "birth_date", "gender", "cpf", "email", "phone", "cep", "street", "number", "complement", "district", "city", "state", "marital_status"] as const;
const STAFF_KEYS = ["status_key", "baptism_date", "membership_date"] as const;

function initialValues(person: PersonDetail | null): Values {
  const values: Values = {};
  for (const key of [...TEXT_KEYS, ...STAFF_KEYS]) {
    const raw = person ? (person[key as keyof PersonDetail] as string | null) : null;
    values[key] = raw ?? "";
  }
  values.cpf = formatCpf(values.cpf);
  values.phone = formatPhone(values.phone);
  values.cep = formatCep(values.cep);
  if (!person) values.status_key = "visitante";
  return values;
}

/**
 * Registration form shared by the secretariat, the person and the family manager.
 * "staff" adds the church fields (status, baptism, membership); "self" locks the login e-mail.
 */
export function PersonForm({
  person,
  fields,
  statuses,
  mode,
  submitLabel = "Salvar",
  onSubmit,
}: {
  person: PersonDetail | null;
  fields: CustomField[];
  statuses?: Status[];
  mode: "staff" | "self" | "family";
  submitLabel?: string;
  onSubmit: (body: Record<string, unknown>) => Promise<void>;
}) {
  const [values, setValues] = useState<Values>(() => initialValues(person));
  const [custom, setCustom] = useState<Record<string, unknown>>(() => ({ ...(person?.custom_fields ?? {}) }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [cepState, setCepState] = useState<"idle" | "loading" | "missing">("idle");

  const set = (key: string, value: string) => {
    setSaved(false);
    setValues((v) => ({ ...v, [key]: value }));
  };

  async function changeCep(raw: string) {
    const formatted = formatCep(raw);
    set("cep", formatted);
    if (digits(formatted).length !== 8) {
      setCepState("idle");
      return;
    }
    setCepState("loading");
    try {
      const address = await api<{ street: string; district: string; city: string; state: string }>(`/people/cep/${digits(formatted)}`);
      setValues((v) => ({ ...v, street: address.street || v.street, district: address.district || v.district, city: address.city || v.city, state: address.state || v.state }));
      setCepState("idle");
    } catch {
      setCepState("missing");
    }
  }

  const cpfError = values.cpf && digits(values.cpf).length === 11 && !isValidCpf(values.cpf) ? "CPF inválido. Confira os números." : null;
  const lockEmail = mode === "self" && person?.has_account;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (cpfError) return;
    setBusy(true);
    setError(null);
    const body: Record<string, unknown> = {};
    const keys = mode === "staff" ? [...TEXT_KEYS, ...STAFF_KEYS] : TEXT_KEYS;
    for (const key of keys) {
      if (key === "email" && lockEmail) continue;
      const value = values[key].trim();
      if (key === "status_key") {
        if (value) body[key] = value;
        continue;
      }
      body[key] = value === "" ? null : ["cpf", "phone", "cep"].includes(key) ? digits(value) : value;
    }
    body.custom_fields = custom;
    try {
      await onSubmit(body);
      setSaved(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5" noValidate>
      <fieldset className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-2">
        <legend className="title-3 float-left w-full col-span-full mb-1">Dados pessoais</legend>
        <TextField label="Nome completo" value={values.full_name} onChange={(e) => set("full_name", e.target.value)} required autoComplete="name" className="sm:col-span-2" />
        <TextField label="Nome social" hint="Se a pessoa prefere ser chamada por outro nome" value={values.social_name} onChange={(e) => set("social_name", e.target.value)} />
        <TextField label="Apelido" value={values.nickname} onChange={(e) => set("nickname", e.target.value)} />
        <TextField label="Data de nascimento" type="date" value={values.birth_date} onChange={(e) => set("birth_date", e.target.value)} autoComplete="bday" />
        <SelectField label="Gênero" value={values.gender} onChange={(e) => set("gender", e.target.value)}>
          <option value="">Não informado</option>
          {GENDERS.map((g) => (
            <option key={g.value} value={g.value}>
              {g.label}
            </option>
          ))}
        </SelectField>
        <SelectField label="Estado civil" value={values.marital_status} onChange={(e) => set("marital_status", e.target.value)}>
          <option value="">Não informado</option>
          {MARITAL.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </SelectField>
        <TextField label="CPF" hint="Opcional. Usado nos recibos de contribuição" inputMode="numeric" value={values.cpf} onChange={(e) => set("cpf", formatCpf(e.target.value))} error={cpfError} />
      </fieldset>

      <fieldset className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-2">
        <legend className="title-3 float-left w-full col-span-full mb-1">Contato</legend>
        <TextField
          label="E-mail"
          type="email"
          value={values.email}
          onChange={(e) => set("email", e.target.value)}
          disabled={!!lockEmail}
          hint={lockEmail ? "É o e-mail de entrada no app. Para trocar, fale com a secretaria." : undefined}
          autoComplete="email"
        />
        <TextField label="Celular" type="tel" inputMode="tel" placeholder="(11) 91234-5678" value={values.phone} onChange={(e) => set("phone", formatPhone(e.target.value))} autoComplete="tel-national" />
      </fieldset>

      <fieldset className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-6">
        <legend className="title-3 float-left w-full col-span-full mb-1">Endereço</legend>
        <TextField
          label="CEP"
          inputMode="numeric"
          value={values.cep}
          onChange={(e) => changeCep(e.target.value)}
          hint={cepState === "loading" ? "Buscando o endereço…" : cepState === "missing" ? "CEP não encontrado. Preencha o endereço abaixo." : "O endereço é preenchido pelo CEP"}
          autoComplete="postal-code"
          className="sm:col-span-2"
        />
        <TextField label="Rua" value={values.street} onChange={(e) => set("street", e.target.value)} autoComplete="address-line1" className="sm:col-span-4" />
        <TextField label="Número" value={values.number} onChange={(e) => set("number", e.target.value)} className="sm:col-span-2" />
        <TextField label="Complemento" value={values.complement} onChange={(e) => set("complement", e.target.value)} autoComplete="address-line2" className="sm:col-span-4" />
        <TextField label="Bairro" value={values.district} onChange={(e) => set("district", e.target.value)} className="sm:col-span-2" />
        <TextField label="Cidade" value={values.city} onChange={(e) => set("city", e.target.value)} autoComplete="address-level2" className="sm:col-span-3" />
        <SelectField label="UF" value={values.state} onChange={(e) => set("state", e.target.value)} className="sm:col-span-1">
          <option value="" />
          {UFS.map((uf) => (
            <option key={uf}>{uf}</option>
          ))}
        </SelectField>
      </fieldset>

      {mode === "staff" && (
        <fieldset className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-3">
          <legend className="title-3 float-left w-full col-span-full mb-1">Igreja</legend>
          <SelectField label="Situação" value={values.status_key} onChange={(e) => set("status_key", e.target.value)}>
            {(statuses ?? []).filter((s) => s.is_active || s.key === values.status_key).map((s) => (
              <option key={s.key} value={s.key}>
                {s.name}
              </option>
            ))}
          </SelectField>
          <TextField label="Batismo" type="date" value={values.baptism_date} onChange={(e) => set("baptism_date", e.target.value)} />
          <TextField label="Membro desde" type="date" value={values.membership_date} onChange={(e) => set("membership_date", e.target.value)} />
        </fieldset>
      )}

      {fields.length > 0 && (
        <fieldset className="grid gap-4 rounded-card bg-surface p-5 shadow-card sm:grid-cols-2">
          <legend className="title-3 float-left w-full col-span-full mb-1">Informações adicionais</legend>
          {fields.map((f) => (
            <CustomInput key={f.key} field={f} value={custom[f.key]} onChange={(v) => { setSaved(false); setCustom((c) => ({ ...c, [f.key]: v })); }} />
          ))}
        </fieldset>
      )}

      {error && <Notice tone="error" title={error} />}
      {saved && <Notice tone="success" title="Dados salvos." />}
      <Button type="submit" size="large" loading={busy} disabled={!!cpfError || values.full_name.trim().length < 3}>
        {submitLabel}
      </Button>
    </form>
  );
}

function CustomInput({ field, value, onChange }: { field: CustomField; value: unknown; onChange: (value: unknown) => void }) {
  const label = field.required ? `${field.label} *` : field.label;
  switch (field.field_type) {
    case "boolean":
      return <CheckField label={field.label} checked={value === true} onChange={(e) => onChange(e.target.checked)} className="sm:col-span-2" />;
    case "select":
      return (
        <SelectField label={label} value={typeof value === "string" ? value : ""} onChange={(e) => onChange(e.target.value || null)}>
          <option value="">Escolha</option>
          {field.options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </SelectField>
      );
    case "number":
      return <TextField label={label} type="number" inputMode="decimal" value={typeof value === "number" ? String(value) : ""} onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))} />;
    case "date":
      return <TextField label={label} type="date" value={typeof value === "string" ? value : ""} onChange={(e) => onChange(e.target.value || null)} />;
    default:
      return <TextField label={label} value={typeof value === "string" ? value : ""} onChange={(e) => onChange(e.target.value || null)} />;
  }
}
