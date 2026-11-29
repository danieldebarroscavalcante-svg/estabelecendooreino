"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CodeInput } from "@/components/ui/code-input";
import { TextField } from "@/components/ui/field";
import { Notice } from "@/components/ui/notice";
import { api, ApiError, safeNext, type AuthStep } from "@/lib/api";
import { nextUrl } from "@/lib/auth-flow";

const GOOGLE = process.env.NEXT_PUBLIC_GOOGLE_LOGIN === "true";
const RESEND_SECONDS = 30;

export function LoginFlow() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(params.get("erro") === "google" ? "O login com Google não foi concluído. Tente de novo ou use o código por e-mail." : null);
  const [wait, setWait] = useState(0);

  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  async function requestCode(e?: FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/auth/code/request", { method: "POST", body: { email } });
      setStep("code");
      setCode("");
      setWait(RESEND_SECONDS);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível enviar o código.");
    } finally {
      setBusy(false);
    }
  }

  async function verify(value: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await api<AuthStep>("/auth/code/verify", { method: "POST", body: { email, code: value } });
      router.replace(nextUrl(result, next));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível conferir o código.");
      setCode("");
      setBusy(false);
    }
  }

  if (step === "code") {
    return (
      <Card className="reveal">
        <h1 className="title-1">Confira seu e-mail</h1>
        <p className="mt-2 text-text-secondary">
          Enviamos um código de 6 dígitos para <strong className="text-text font-semibold break-all">{email}</strong>. Ele vale por 10 minutos.
        </p>
        <div className="my-7">
          <CodeInput value={code} onChange={setCode} onComplete={verify} invalid={!!error} disabled={busy} />
        </div>
        {error && <Notice tone="error" title={error} className="mb-4" />}
        <Button block size="large" loading={busy} disabled={code.length !== 6} onClick={() => verify(code)}>
          Entrar
        </Button>
        <div className="mt-4 flex flex-wrap justify-between gap-2">
          <Button variant="plain" onClick={() => setStep("email")}>
            Usar outro e-mail
          </Button>
          <Button variant="plain" disabled={wait > 0 || busy} onClick={() => requestCode()}>
            {wait > 0 ? `Reenviar em ${wait}s` : "Reenviar código"}
          </Button>
        </div>
        <p className="footnote text-text-secondary mt-4">No e-mail também há um botão para entrar direto, se você abrir neste aparelho.</p>
      </Card>
    );
  }

  return (
    <Card className="reveal">
      <h1 className="title-1">Entrar</h1>
      <p className="mt-2 text-text-secondary">Sem senha: enviamos um código para o seu e-mail. Se for sua primeira vez, você cria a conta em seguida.</p>
      <form onSubmit={requestCode} className="mt-6 space-y-4" noValidate>
        <TextField label="E-mail" type="email" inputMode="email" autoComplete="email" autoCapitalize="none" required value={email} onChange={(e) => setEmail(e.target.value.trim())} placeholder="voce@exemplo.com" />
        {error && <Notice tone="error" title={error} />}
        <Button type="submit" block size="large" loading={busy} disabled={!/^\S+@\S+\.\S+$/.test(email)}>
          Continuar
        </Button>
      </form>
      {GOOGLE && (
        <>
          <div className="my-5 flex items-center gap-3 footnote text-text-secondary" aria-hidden="true">
            <span className="h-px flex-1 bg-separator" />
            ou
            <span className="h-px flex-1 bg-separator" />
          </div>
          <a href={`/api/v1/auth/google/start?next_path=${encodeURIComponent(next)}`} className="flex min-h-[50px] w-full items-center justify-center gap-2 rounded-[14px] bg-fill font-semibold text-text hover:opacity-90">
            Entrar com Google
          </a>
        </>
      )}
    </Card>
  );
}
