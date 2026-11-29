"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { LinkButton } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError, type AuthStep } from "@/lib/api";
import { nextUrl } from "@/lib/auth-flow";

/** Magic link from the e-mail. The token comes after "#", so it never reaches server logs. */
export default function MagicLinkPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const token = window.location.hash.slice(1);
    history.replaceState(null, "", window.location.pathname);
    const attempt = token ? api<AuthStep>("/auth/link/verify", { method: "POST", body: { token } }) : Promise.reject(new ApiError(400, "no_token", "Link incompleto. Peça um novo código."));
    attempt
      .then((step) => router.replace(nextUrl(step, "/app")))
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível entrar pelo link."));
  }, [router]);

  return (
    <Card className="text-center">
      {error ? (
        <>
          <Notice tone="error" title={error} />
          <LinkButton href="/entrar" block size="large" className="mt-5">
            Pedir um novo código
          </LinkButton>
        </>
      ) : (
        <div className="flex flex-col items-center gap-3 py-6 text-text-secondary">
          <Spinner size={28} />
          Entrando…
        </div>
      )}
    </Card>
  );
}
