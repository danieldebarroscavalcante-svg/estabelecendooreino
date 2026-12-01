"use client";

import { useEffect, useState } from "react";

import { Logo } from "@/components/brand/logo";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/people";

type Card = { name: string; status: string; membership_date: string | null; church: string | null; qr: string; issued_at: string | null };

/** Digital membership card (F1-19). The QR holds an opaque code: no name, CPF or any personal data. */
export default function CarteirinhaPage() {
  const [card, setCard] = useState<Card | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Card>("/me/card")
      .then(setCard)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar a carteirinha."));
  }, []);

  return (
    <>
      <NavBar title="Carteirinha" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle subtitle="Mostre na recepção para registrar sua presença.">Carteirinha</LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!card ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <section className="mt-4 overflow-hidden rounded-[22px] bg-surface shadow-card" aria-label="Carteirinha de membro">
            <div className="flex items-center gap-3 bg-accent px-5 py-4 text-on-accent">
              <Logo size={36} />
              <div className="min-w-0">
                <p className="headline truncate">{card.church ?? "Ministério Estabelecendo o Reino"}</p>
                <p className="footnote opacity-80">Carteirinha digital</p>
              </div>
            </div>
            <div className="px-5 py-5 text-center">
              <p className="title-1">{card.name}</p>
              <p className="text-text-secondary mt-1">
                {card.status}
                {card.membership_date && ` · membro desde ${formatDate(card.membership_date)}`}
              </p>
              {/* White behind the QR in both themes, so any reader can scan it. */}
              <div className="mx-auto mt-5 w-fit rounded-control bg-white p-3">
                {/* eslint-disable-next-line @next/next/no-img-element -- data URI from the API */}
                <img src={card.qr} alt="QR code da carteirinha" className="h-60 w-60" />
              </div>
              <p className="footnote text-text-secondary mt-4">Aumente o brilho da tela se o leitor demorar. Não compartilhe prints da carteirinha; se precisar, a secretaria emite outra.</p>
            </div>
          </section>
        )}
      </main>
    </>
  );
}
