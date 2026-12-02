"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Markdown } from "@/components/markdown";
import { Button, LinkButton } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError, safeNext, type AuthStep } from "@/lib/api";
import { nextUrl } from "@/lib/auth-flow";

type Purpose = { key: string; label: string; description: string; legal_basis: string; required: boolean };
type Info = { email: string; name: string | null; documents: { id: number; kind: string; version: string; title: string }[]; purposes: Purpose[] };

export function Registration() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const [info, setInfo] = useState<Info | null>(null);
  const [fatal, setFatal] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [adult, setAdult] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [consents, setConsents] = useState<Record<string, boolean>>({ participacao: true });
  const [reading, setReading] = useState<{ title: string; content_md: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Info>("/auth/register")
      .then((data) => {
        setInfo(data);
        setName(data.name ?? "");
      })
      .catch((e) => setFatal(e instanceof ApiError ? e.message : "Não foi possível abrir o cadastro."));
  }, []);

  async function read(kind: string) {
    setReading(await api<{ title: string; content_md: string }>(`/legal/${kind}`));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!info) return;
    setBusy(true);
    setError(null);
    try {
      const step = await api<AuthStep>("/auth/register", {
        method: "POST",
        body: { full_name: name.trim(), document_ids: accepted ? info.documents.map((d) => d.id) : [], consents, adult },
      });
      router.replace(nextUrl(step, next));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar a conta.");
      setBusy(false);
    }
  }

  if (fatal) {
    return (
      <Card>
        <Notice tone="error" title={fatal} />
        <LinkButton href="/entrar" block size="large" className="mt-5">
          Voltar para o início
        </LinkButton>
      </Card>
    );
  }
  if (!info) {
    return (
      <div className="grid place-items-center py-16 text-text-secondary">
        <Spinner size={28} />
      </div>
    );
  }

  return (
    <Card className="reveal">
      <h1 className="title-1">Criar sua conta</h1>
      <p className="mt-2 text-text-secondary break-all">{info.email}</p>
      <form onSubmit={submit} className="mt-6 space-y-6">
        <TextField label="Nome completo" autoComplete="name" required minLength={3} value={name} onChange={(e) => setName(e.target.value)} />

        <fieldset>
          <legend className="headline mb-1">Seus dados, suas escolhas</legend>
          <p className="footnote text-text-secondary mb-3">Você pode mudar estas opções depois, em Eu → Privacidade e dados.</p>
          <ul className="divide-y divide-separator/70 rounded-card bg-surface-raised">
            {info.purposes.map((p) => (
              <li key={p.key} className="flex items-start gap-3 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="font-medium">
                    {p.label}
                    {p.required && <span className="footnote text-text-secondary font-normal"> · necessário</span>}
                  </p>
                  <p className="footnote text-text-secondary">{p.description}</p>
                  <p className="caption text-text-secondary mt-1">{p.legal_basis}</p>
                </div>
                <Toggle label={p.label} checked={!!consents[p.key]} onChange={(v) => setConsents({ ...consents, [p.key]: v })} />
              </li>
            ))}
          </ul>
        </fieldset>

        <label className="flex items-start gap-3">
          <input type="checkbox" required className="mt-1 h-5 w-5 shrink-0 accent-[var(--accent)]" checked={adult} onChange={(e) => setAdult(e.target.checked)} />
          <span>Tenho 18 anos ou mais. Quem é menor de idade é cadastrado por um dos pais, na família.</span>
        </label>

        <label className="flex items-start gap-3">
          <input type="checkbox" required className="mt-1 h-5 w-5 shrink-0 accent-[var(--accent)]" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
          <span>
            Li e aceito o{" "}
            <button type="button" className="text-accent-text underline underline-offset-2" onClick={() => read("termos")}>
              termo de uso
            </button>{" "}
            e a{" "}
            <button type="button" className="text-accent-text underline underline-offset-2" onClick={() => read("privacidade")}>
              política de privacidade
            </button>
            .
          </span>
        </label>

        {!consents.participacao && <Notice tone="warning" title="Sem registrar sua participação, o app não consegue funcionar para você." />}
        {error && <Notice tone="error" title={error} />}
        <Button type="submit" block size="large" loading={busy} disabled={!accepted || !adult || !consents.participacao || name.trim().length < 3}>
          Criar conta
        </Button>
      </form>
      <Sheet open={!!reading} onClose={() => setReading(null)} title={reading?.title ?? ""}>
        {reading && <Markdown>{reading.content_md}</Markdown>}
      </Sheet>
    </Card>
  );
}
