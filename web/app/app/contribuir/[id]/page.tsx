"use client";

import { useParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { brl, dateBR, formatCpf, type Donation } from "@/lib/giving";

/** The receipt of a confirmed contribution, ready to print or save as PDF. */
export default function ComprovantePage() {
  return (
    <Suspense>
      <Receipt />
    </Suspense>
  );
}

function Receipt() {
  const { id } = useParams<{ id: string }>();
  const [d, setD] = useState<Donation | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<Donation>(`/me/giving/${id}`)
      .then(setD)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [id]);

  return (
    <>
      <NavBar title="Comprovante" back={{ href: "/app/contribuir", label: "Contribuir" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!d ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : d.status !== "confirmada" ? (
          <Notice tone="info" title="Ainda aguardando a conferência da tesouraria" className="mt-4" />
        ) : (
          <article className="mt-4 rounded-card bg-surface p-6 shadow-card print:shadow-none">
            <p className="footnote text-text-secondary">Ministério Estabelecendo o Reino · CNPJ 32.075.447/0001-16</p>
            <h1 className="title-1 mt-2">Comprovante de contribuição</h1>
            <p className="footnote text-text-secondary">Recibo nº {d.receipt_number}</p>
            <dl className="mt-6 space-y-3">
              {[
                ["Valor", brl(d.amount)],
                ["Destino", d.fund],
                ["Data do pagamento", d.paid_on ? dateBR(d.paid_on) : ""],
                ["Forma", d.method],
                ["Contribuinte", d.person?.name ?? ""],
                ...(d.person?.cpf ? [["CPF", formatCpf(d.person.cpf)]] : []),
              ].map(([label, value]) => (
                <div key={label} className="flex justify-between gap-4 border-b border-separator/70 pb-2">
                  <dt className="text-text-secondary">{label}</dt>
                  <dd className="text-right font-medium">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="footnote text-text-secondary mt-6">Recebemos esta contribuição voluntária. Obrigado pela fidelidade e generosidade.</p>
            <Button variant="secondary" className="mt-6 print:hidden" onClick={() => window.print()}>
              <Icon name="download" size={18} />
              Imprimir ou salvar em PDF
            </Button>
          </article>
        )}
      </main>
    </>
  );
}
