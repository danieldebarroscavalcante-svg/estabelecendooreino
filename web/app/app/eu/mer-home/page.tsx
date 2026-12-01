"use client";

import { useEffect, useState } from "react";

import { CellMap } from "@/components/cells/cell-map";
import { Button } from "@/components/ui/button";
import { TextArea } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { List, ListRow } from "@/components/ui/list";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import type { PublicCell } from "@/lib/cells";

type Mine = { id: string; name: string; meeting: string; address: string; role_label: string; leaders: string[]; description: string | null };

/** The person's groups, with the address, or the map to find one (F1-20, F1-22). */
export default function MeuMerHomePage() {
  const [mine, setMine] = useState<{ label: string; items: Mine[] } | null>(null);
  const [map, setMap] = useState<PublicCell[] | null>(null);
  const [chosen, setChosen] = useState<PublicCell | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<{ label: string; items: Mine[] }>("/me/cells"), api<{ items: PublicCell[] }>("/public/cells")])
      .then(([m, p]) => {
        setMine(m);
        setMap(p.items);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, []);

  const label = mine?.label ?? "MER HOME";
  const others = (map ?? []).filter((c) => !mine?.items.some((m) => m.id === c.id));
  return (
    <>
      <NavBar title={label} back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle subtitle="Pequenos grupos nas casas, durante a semana.">{mine?.items.length ? `Meu ${label}` : `Encontre um ${label}`}</LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!mine || !map ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <>
            {mine.items.map((c) => (
              <List key={c.id} header={c.name} footer={c.description ?? undefined}>
                <ListRow title={c.meeting} leading={<Icon name="calendar" />} />
                <ListRow title={c.address} subtitle="Endereço: não compartilhe fora do grupo" leading={<Icon name="home" />} />
                {c.leaders.length > 0 && <ListRow title={c.leaders.join(", ")} subtitle="Liderança" leading={<Icon name="people" />} />}
              </List>
            ))}
            {others.length > 0 && (
              <section className="mt-8">
                <h2 className="footnote uppercase tracking-[0.02em] text-text-secondary px-4 mb-1.5">{mine.items.length ? "Outros grupos" : "Grupos perto de você"}</h2>
                <CellMap
                  points={others.filter((c) => c.latitude !== null).map((c) => ({ id: c.id, latitude: c.latitude!, longitude: c.longitude!, label: `${c.name} · ${c.meeting}` }))}
                  onSelect={(id) => setChosen(others.find((c) => c.id === id) ?? null)}
                  className="h-64"
                />
                <List>
                  {others.map((c) => (
                    <li key={c.id}>
                      <button type="button" onClick={() => setChosen(c)} className="flex min-h-[52px] w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-fill">
                        <span className="min-w-0 flex-1">
                          <span className="block truncate">{c.name}</span>
                          <span className="block footnote text-text-secondary">
                            {c.meeting}
                            {c.district && ` · ${c.district}`}
                          </span>
                        </span>
                        <Icon name="chevron" size={18} className="text-text-secondary/70" />
                      </button>
                    </li>
                  ))}
                </List>
              </section>
            )}
          </>
        )}
      </main>
      <JoinSheet cell={chosen} onClose={() => setChosen(null)} />
    </>
  );
}

function JoinSheet({ cell, onClose }: { cell: PublicCell | null; onClose: () => void }) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function close() {
    setDone(false);
    setMessage("");
    setError(null);
    onClose();
  }

  async function send() {
    if (!cell) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/cells/${cell.id}/join`, { method: "POST", body: { message: message || null } });
      setDone(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível enviar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={!!cell} onClose={close} title={cell?.name ?? ""}>
      {done ? (
        <div className="py-4 text-center" role="status">
          <Icon name="check" size={40} className="mx-auto text-success" />
          <p className="title-2 mt-3">Pedido enviado</p>
          <p className="text-text-secondary mt-2">O líder vai falar com você. O endereço chega por e-mail quando ele aceitar.</p>
        </div>
      ) : (
        <div className="space-y-4">
          <p className="text-text-secondary">
            {cell?.meeting}
            {cell?.district && ` · ${cell.district}`}
          </p>
          <TextArea label="Quer contar algo ao líder?" hint="Opcional" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={500} />
          {error && <Notice tone="error" title={error} />}
          <Button block size="large" loading={busy} onClick={send}>
            Quero participar
          </Button>
        </div>
      )}
    </Sheet>
  );
}
