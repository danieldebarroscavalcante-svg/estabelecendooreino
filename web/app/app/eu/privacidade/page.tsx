"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { TextArea } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { List, ListButton, ListLink, ListRow } from "@/components/ui/list";
import { NavBar, LargeTitle } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";
import { api, ApiError } from "@/lib/api";

type Consent = { purpose: string; label: string; description: string; legal_basis: string; required: boolean; granted: boolean };
type DataRequest = { id: string; kind: string; status: string; due_at: string; created_at: string };
type Privacy = { consents: Consent[]; requests: DataRequest[] };

const KIND = { acesso: "Acesso", correcao: "Correção", exclusao: "Exclusão" } as Record<string, string>;
const STATUS = { aberto: "Em andamento", concluido: "Concluído", recusado: "Recusado" } as Record<string, string>;

export default function PrivacidadePage() {
  const [data, setData] = useState<Privacy | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sheet, setSheet] = useState<"correcao" | "exclusao" | null>(null);
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => api<Privacy>("/me/privacy").then(setData), []);
  useEffect(() => {
    load().catch(() => setError("Não foi possível carregar."));
  }, [load]);

  async function toggle(consent: Consent, granted: boolean) {
    setError(null);
    try {
      await api(`/me/consents/${consent.purpose}`, { method: "PUT", body: { granted } });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    }
  }

  async function request() {
    if (!sheet) return;
    setBusy(true);
    try {
      await api("/me/data-requests", { method: "POST", body: { kind: sheet, details: details || null } });
      setSheet(null);
      setDetails("");
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível enviar o pedido.");
      setSheet(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <NavBar title="Privacidade" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4">
        <LargeTitle subtitle="Você decide o que a igreja faz com seus dados (LGPD).">Privacidade e dados</LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!data ? (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        ) : (
          <>
            <List header="Autorizações">
              {data.consents.map((c) => (
                <li key={c.purpose}>
                  <div className="flex items-start gap-3 px-4 py-3">
                    <div className="min-w-0 flex-1">
                      <p>{c.label}</p>
                      <p className="footnote text-text-secondary">{c.description}</p>
                      <p className="caption text-text-secondary mt-1">{c.legal_basis}</p>
                    </div>
                    <Toggle label={c.label} checked={c.granted} disabled={c.required && c.granted} onChange={(v) => toggle(c, v)} />
                  </div>
                </li>
              ))}
            </List>
            <p className="footnote text-text-secondary px-4 -mt-4">A participação na igreja é necessária para usar o app. Para retirá-la, peça a exclusão dos seus dados.</p>

            <List header="Seus direitos" footer="A igreja responde em até 15 dias.">
              <ListLink href="/api/v1/me/data-export" external title="Baixar meus dados" subtitle="Arquivo com tudo o que a igreja guarda sobre você" leading={<Icon name="download" />} />
              <ListButton title="Pedir correção" leading={<Icon name="list" />} onClick={() => setSheet("correcao")} />
              <ListButton title="Pedir exclusão dos meus dados" destructive leading={<Icon name="close" />} onClick={() => setSheet("exclusao")} />
            </List>

            {data.requests.length > 0 && (
              <List header="Seus pedidos">
                {data.requests.map((r) => (
                  <ListRow key={r.id} title={KIND[r.kind] ?? r.kind} subtitle={`Aberto em ${new Date(r.created_at).toLocaleDateString("pt-BR")}`} detail={STATUS[r.status] ?? r.status} />
                ))}
              </List>
            )}

            <List header="Documentos">
              <ListLink href="/privacidade" title="Política de privacidade" />
              <ListLink href="/termos" title="Termo de uso" />
              <ListLink href="mailto:privacidade@estabelecendooreino.com" external title="Falar com o encarregado" subtitle="privacidade@estabelecendooreino.com" />
            </List>
          </>
        )}
      </main>
      <Sheet open={!!sheet} onClose={() => setSheet(null)} title={sheet === "exclusao" ? "Excluir meus dados" : "Corrigir meus dados"}>
        {sheet === "exclusao" ? (
          <Notice tone="warning" title="Sua conta será desativada.">
            Nome, contatos e endereço serão apagados. O histórico que sobrar fica anônimo, e registros de contribuições ficam guardados pelo prazo da lei fiscal. A secretaria confirma o pedido.
          </Notice>
        ) : (
          <p className="text-text-secondary">Conte o que está errado. A secretaria corrige e avisa você.</p>
        )}
        <TextArea label={sheet === "exclusao" ? "Motivo (opcional)" : "O que precisa ser corrigido"} className="mt-4" value={details} onChange={(e) => setDetails(e.target.value)} maxLength={2000} />
        <Button block size="large" className="mt-5" variant={sheet === "exclusao" ? "destructive" : "primary"} loading={busy} disabled={sheet === "correcao" && details.trim().length < 5} onClick={request}>
          Enviar pedido
        </Button>
      </Sheet>
    </>
  );
}
