"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";

type Link_ = { url: string; qr: string };
type Campaign = { signup: Link_; visitor: Link_ };

const CARDS = [
  { key: "signup" as const, title: "Cadastro da família", text: "Para os membros e frequentadores: entram com o e-mail, completam os dados e cadastram a família." },
  { key: "visitor" as const, title: "Sou visitante", text: "Para quem veio pela primeira vez: deixa nome e celular para a equipe procurar." },
];

/** Links and QR codes to project in the service and to send in the groups (F1-10). */
export default function CampanhaPage() {
  const [data, setData] = useState<Campaign | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [projecting, setProjecting] = useState<keyof Campaign | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    api<Campaign>("/people/campaign")
      .then(setData)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, []);

  async function copy(url: string) {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(url);
      setTimeout(() => setCopied(null), 2000);
    } catch {
      /* the link stays visible to copy by hand */
    }
  }

  if (projecting && data) {
    const card = CARDS.find((c) => c.key === projecting)!;
    return (
      <div className="fixed inset-0 z-50 grid place-items-center bg-white p-8 text-center text-[#1D1D1F]">
        <div>
          <p className="text-[clamp(2rem,5vw,4rem)] font-bold tracking-tight">{card.title}</p>
          {/* eslint-disable-next-line @next/next/no-img-element -- data URI from the API */}
          <img src={data[projecting].qr} alt={`QR code: ${card.title}`} className="mx-auto mt-6 h-[min(60vh,60vw)] w-[min(60vh,60vw)]" />
          <p className="mt-6 text-[clamp(1.25rem,2.5vw,2rem)]">Aponte a câmera do celular</p>
          <p className="mt-2 text-[clamp(1rem,2vw,1.5rem)] text-[#6E6E73]">{data[projecting].url.replace(/^https?:\/\//, "").replace("?origem=qr", "")}</p>
          <button type="button" onClick={() => setProjecting(null)} className="mt-8 rounded-full bg-[#F2F2F7] px-5 py-2.5 text-[#1D1D1F]">
            Fechar
          </button>
        </div>
      </div>
    );
  }

  return (
    <>
      <Link href="/painel/pessoas" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Pessoas
      </Link>
      <h1 className="title-large mt-2">Campanha de cadastro</h1>
      <p className="text-text-secondary mt-1">Projete o QR no culto ou mande o link nos grupos. Cada cadastro chega em Novos cadastros para a secretaria conferir.</p>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!data ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <div className="mt-8 grid gap-6 md:grid-cols-2">
          {CARDS.map((card) => (
            <section key={card.key} className="rounded-card bg-surface p-5 shadow-card">
              <h2 className="title-2">{card.title}</h2>
              <p className="footnote text-text-secondary mt-1">{card.text}</p>
              <div className="mt-4 rounded-control bg-white p-3">
                {/* eslint-disable-next-line @next/next/no-img-element -- data URI from the API */}
                <img src={data[card.key].qr} alt={`QR code: ${card.title}`} className="mx-auto h-56 w-56" />
              </div>
              <p className="footnote mt-3 break-all text-text-secondary">{data[card.key].url}</p>
              <div className="mt-4 flex flex-wrap gap-2">
                <Button size="small" onClick={() => setProjecting(card.key)}>
                  Projetar
                </Button>
                <Button size="small" variant="secondary" onClick={() => copy(data[card.key].url)}>
                  {copied === data[card.key].url ? "Copiado" : "Copiar link"}
                </Button>
                <a href={data[card.key].qr} download={`qr-${card.key}.svg`} className="inline-flex min-h-[34px] items-center px-3.5 text-accent-text footnote">
                  Baixar QR
                </a>
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  );
}
