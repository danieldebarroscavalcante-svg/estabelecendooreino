"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError } from "@/lib/api";
import type { CustomField, Status } from "@/lib/people";

const TYPE_LABELS: Record<CustomField["field_type"], string> = { text: "Texto", number: "Número", date: "Data", boolean: "Sim ou não", select: "Lista de opções" };
const PROTECTED = new Set(["visitante", "membro"]);

export default function ConfiguracoesCadastroPage() {
  const [statuses, setStatuses] = useState<Status[] | null>(null);
  const [fields, setFields] = useState<CustomField[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [newStatus, setNewStatus] = useState(false);
  const [newField, setNewField] = useState(false);

  const load = useCallback(
    () =>
      Promise.all([api<Status[]>("/people/statuses"), api<CustomField[]>("/people/fields?all=true")])
        .then(([s, f]) => {
          setStatuses(s);
          setFields(f);
        })
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  async function patch(path: string, body: unknown) {
    setError(null);
    try {
      await api(path, { method: "PATCH", body });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    }
  }

  return (
    <>
      <Link href="/painel/pessoas" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Pessoas
      </Link>
      <h1 className="title-large mt-2">Configurar cadastro</h1>
      <p className="text-text-secondary mt-1">Situações de cadastro e campos adicionais da ficha de cada pessoa.</p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!statuses || !fields ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : (
        <>
          <section className="mt-8">
            <div className="flex items-center justify-between gap-3 mb-3">
              <h2 className="title-2">Situações</h2>
              <Button size="small" variant="secondary" onClick={() => setNewStatus(true)}>
                Nova situação
              </Button>
            </div>
            <div className="overflow-x-auto rounded-card bg-surface shadow-card">
              <table className="w-full text-left">
                <thead className="footnote text-text-secondary">
                  <tr>
                    <th className="px-4 py-3 font-medium">Nome</th>
                    <th className="px-4 py-3 font-medium">Conta como membro</th>
                    <th className="px-4 py-3 font-medium">Entra no app</th>
                    <th className="px-4 py-3 font-medium">Ativa</th>
                  </tr>
                </thead>
                <tbody>
                  {statuses.map((s) => (
                    <tr key={s.key} className="border-t border-separator/70">
                      <td className="px-4 py-3">{s.name}</td>
                      <td className="px-4 py-3">
                        <Toggle label={`${s.name}: conta como membro`} checked={s.counts_as_member} onChange={(v) => patch(`/people/statuses/${s.key}`, { counts_as_member: v })} />
                      </td>
                      <td className="px-4 py-3">
                        <Toggle label={`${s.name}: entra no app`} checked={s.allows_login} onChange={(v) => patch(`/people/statuses/${s.key}`, { allows_login: v })} />
                      </td>
                      <td className="px-4 py-3">
                        <Toggle label={`${s.name}: ativa`} checked={s.is_active} disabled={PROTECTED.has(s.key)} onChange={(v) => patch(`/people/statuses/${s.key}`, { is_active: v })} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="footnote text-text-secondary mt-2 px-1">
              &ldquo;Conta como membro&rdquo; dá as permissões de membro no app. Sem &ldquo;Entra no app&rdquo;, a pessoa mantém o histórico mas não acessa (transferidos e falecidos). Visitante e Membro são usados pelo sistema e ficam sempre ativos.
            </p>
          </section>

          <section className="mt-10">
            <div className="flex items-center justify-between gap-3 mb-3">
              <h2 className="title-2">Campos adicionais</h2>
              <Button size="small" variant="secondary" onClick={() => setNewField(true)}>
                Novo campo
              </Button>
            </div>
            {fields.length === 0 ? (
              <p className="rounded-card bg-surface p-6 text-center text-text-secondary shadow-card">Nenhum campo adicional. Use para informações que a igreja quer guardar e que não estão na ficha, como profissão ou tamanho de camiseta.</p>
            ) : (
              <div className="overflow-x-auto rounded-card bg-surface shadow-card">
                <table className="w-full text-left">
                  <thead className="footnote text-text-secondary">
                    <tr>
                      <th className="px-4 py-3 font-medium">Campo</th>
                      <th className="px-4 py-3 font-medium">Tipo</th>
                      <th className="px-4 py-3 font-medium">Obrigatório</th>
                      <th className="px-4 py-3 font-medium">Ativo</th>
                    </tr>
                  </thead>
                  <tbody>
                    {fields.map((f) => (
                      <tr key={f.key} className="border-t border-separator/70">
                        <td className="px-4 py-3">
                          {f.label}
                          {f.field_type === "select" && <span className="block footnote text-text-secondary">{f.options.join(", ")}</span>}
                        </td>
                        <td className="px-4 py-3 text-text-secondary">{TYPE_LABELS[f.field_type]}</td>
                        <td className="px-4 py-3">
                          <Toggle label={`${f.label}: obrigatório`} checked={f.required} onChange={(v) => patch(`/people/fields/${f.key}`, { required: v })} />
                        </td>
                        <td className="px-4 py-3">
                          <Toggle label={`${f.label}: ativo`} checked={f.is_active} onChange={(v) => patch(`/people/fields/${f.key}`, { is_active: v })} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
      <NewStatusSheet open={newStatus} onClose={() => setNewStatus(false)} onDone={load} />
      <NewFieldSheet open={newField} onClose={() => setNewField(false)} onDone={load} />
    </>
  );
}

function NewStatusSheet({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [member, setMember] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function close() {
    setName("");
    setMember(true);
    setError(null);
    onClose();
  }

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await api("/people/statuses", { method: "POST", body: { name, counts_as_member: member } });
      await onDone();
      close();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={close} title="Nova situação">
      <div className="space-y-5">
        <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex.: Em integração" />
        <CheckField label="Conta como membro" hint="Dá as permissões de membro no app" checked={member} onChange={(e) => setMember(e.target.checked)} />
        {error && <Notice tone="error" title={error} />}
        <Button block loading={busy} disabled={name.trim().length < 2} onClick={submit}>
          Criar
        </Button>
      </div>
    </Sheet>
  );
}

function NewFieldSheet({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [label, setLabel] = useState("");
  const [type, setType] = useState<CustomField["field_type"]>("text");
  const [options, setOptions] = useState("");
  const [required, setRequired] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function close() {
    setLabel("");
    setType("text");
    setOptions("");
    setRequired(false);
    setError(null);
    onClose();
  }

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const body = { label, field_type: type, required, options: type === "select" ? options.split(",").map((o) => o.trim()).filter(Boolean) : undefined };
      await api("/people/fields", { method: "POST", body });
      await onDone();
      close();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível criar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={close} title="Novo campo">
      <div className="space-y-5">
        <TextField label="Nome do campo" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Ex.: Profissão" />
        <SelectField label="Tipo" value={type} onChange={(e) => setType(e.target.value as CustomField["field_type"])}>
          {Object.entries(TYPE_LABELS).map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </SelectField>
        {type === "select" && <TextField label="Opções" hint="Separadas por vírgula" value={options} onChange={(e) => setOptions(e.target.value)} placeholder="P, M, G, GG" />}
        <CheckField label="Obrigatório" hint="A ficha mostra o campo com asterisco" checked={required} onChange={(e) => setRequired(e.target.checked)} />
        {error && <Notice tone="error" title={error} />}
        <Button block loading={busy} disabled={label.trim().length < 2} onClick={submit}>
          Criar
        </Button>
      </div>
    </Sheet>
  );
}
