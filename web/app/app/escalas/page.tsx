"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import {
  type MySchedules,
  serviceWhen,
  shortDate,
  STATUS_LABEL,
  SWAP_LABEL,
} from "@/lib/schedules";

type Item = MySchedules["items"][number];

/** The volunteer's schedules: confirm, decline, ask for a swap and tell when they cannot serve (F1-26). */
export default function MinhasEscalasPage() {
  const [data, setData] = useState<MySchedules | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [declining, setDeclining] = useState<Item | null>(null);
  const [swapping, setSwapping] = useState<Item | null>(null);

  const load = useCallback(
    () =>
      api<MySchedules>("/me/schedules")
        .then(setData)
        .catch((e) =>
          setError(
            e instanceof ApiError ? e.message : "Não foi possível carregar.",
          ),
        ),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function act(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await load();
      return true;
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Não foi possível concluir.",
      );
      return false;
    }
  }

  return (
    <>
      <NavBar title="Escalas" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle subtitle="Quando você serve e com quem.">
          Minhas escalas
        </LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!data ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <>
            {data.swap_requests.map((r) => (
              <section
                key={r.id}
                className="mt-4 rounded-card bg-surface p-4 shadow-card"
              >
                <p className="headline">
                  {r.from} pediu para você assumir a escala
                </p>
                <p className="footnote text-text-secondary mt-1">{r.label}</p>
                <div className="mt-3 flex gap-2">
                  <Button
                    size="small"
                    onClick={() =>
                      act(
                        api(`/me/swaps/${r.id}/answer`, {
                          method: "POST",
                          body: { accept: true },
                        }),
                      )
                    }
                  >
                    Aceitar
                  </Button>
                  <Button
                    size="small"
                    variant="secondary"
                    onClick={() =>
                      act(
                        api(`/me/swaps/${r.id}/answer`, {
                          method: "POST",
                          body: { accept: false },
                        }),
                      )
                    }
                  >
                    Não posso
                  </Button>
                </div>
                <p className="footnote text-text-secondary mt-2">
                  Se aceitar, a liderança do ministério ainda aprova a troca.
                </p>
              </section>
            ))}

            {data.items.length === 0 ? (
              <div className="mt-6 rounded-card bg-surface p-6 text-center shadow-card">
                <Icon
                  name="calendar"
                  size={36}
                  className="mx-auto text-accent-text"
                />
                <p className="headline mt-3">Nenhuma escala por agora</p>
                <p className="footnote text-text-secondary mt-1">
                  Quando a liderança publicar uma escala com você, ela aparece
                  aqui e chega por e-mail.
                </p>
              </div>
            ) : (
              <ul className="mt-4 space-y-3">
                {data.items.map((item) => (
                  <li
                    key={item.id}
                    className="rounded-card bg-surface p-4 shadow-card"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="headline">{serviceWhen(item.service)}</p>
                        <p className="footnote text-text-secondary">
                          {item.service.name} · {item.ministry} ·{" "}
                          {item.function}
                        </p>
                      </div>
                      <span
                        className={cn(
                          "shrink-0 rounded-full px-2.5 py-1 footnote",
                          item.status === "confirmado"
                            ? "bg-success/15 text-success"
                            : item.status === "recusado"
                              ? "bg-danger/15 text-danger"
                              : "bg-fill",
                        )}
                      >
                        {STATUS_LABEL[item.status]}
                      </span>
                    </div>
                    {item.team.length > 0 && (
                      <p className="footnote mt-2">
                        Com:{" "}
                        {item.team
                          .map((t) => `${t.name} (${t.function})`)
                          .join(", ")}
                      </p>
                    )}
                    {item.swap && (
                      <p className="footnote text-text-secondary mt-2">
                        {SWAP_LABEL[item.swap.status]} (
                        {item.swap.colleague.name}).
                      </p>
                    )}
                    {item.status === "recusado" && (
                      <p className="footnote text-text-secondary mt-2">
                        Você avisou que não pode
                        {item.decline_reason ? `: ${item.decline_reason}` : ""}.
                        A liderança foi avisada.
                      </p>
                    )}
                    {(item.status === "pendente" ||
                      item.status === "confirmado") &&
                      !item.swap && (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {item.status === "pendente" && (
                            <Button
                              size="small"
                              onClick={() =>
                                act(
                                  api(`/me/schedules/${item.id}/respond`, {
                                    method: "POST",
                                    body: { action: "confirmar" },
                                  }),
                                )
                              }
                            >
                              Confirmar
                            </Button>
                          )}
                          <Button
                            size="small"
                            variant="secondary"
                            onClick={() => setSwapping(item)}
                          >
                            Pedir troca
                          </Button>
                          <Button
                            size="small"
                            variant="plain"
                            className="text-danger"
                            onClick={() => setDeclining(item)}
                          >
                            Não posso
                          </Button>
                        </div>
                      )}
                  </li>
                ))}
              </ul>
            )}

            <Unavailability blocks={data.blocks} act={act} />
          </>
        )}
      </main>
      <DeclineSheet
        item={declining}
        onClose={() => setDeclining(null)}
        act={act}
      />
      <SwapSheet key={swapping?.id ?? "none"} item={swapping} onClose={() => setSwapping(null)} act={act} />
    </>
  );
}

function DeclineSheet({
  item,
  onClose,
  act,
}: {
  item: Item | null;
  onClose: () => void;
  act: (p: Promise<unknown>) => Promise<boolean>;
}) {
  const [reason, setReason] = useState("");
  return (
    <Sheet open={item !== null} onClose={onClose} title="Não vou poder servir">
      {item && (
        <div className="space-y-4">
          <p className="text-text-secondary">
            {serviceWhen(item.service)} · {item.ministry} · {item.function}. A
            liderança recebe um aviso para chamar outra pessoa.
          </p>
          <TextField
            label="Motivo (opcional)"
            value={reason}
            maxLength={200}
            onChange={(e) => setReason(e.target.value)}
          />
          <Button
            block
            variant="destructive"
            onClick={async () => {
              if (
                await act(
                  api(`/me/schedules/${item.id}/respond`, {
                    method: "POST",
                    body: { action: "recusar", reason: reason || null },
                  }),
                )
              ) {
                setReason("");
                onClose();
              }
            }}
          >
            Avisar que não posso
          </Button>
        </div>
      )}
    </Sheet>
  );
}

function SwapSheet({
  item,
  onClose,
  act,
}: {
  item: Item | null;
  onClose: () => void;
  act: (p: Promise<unknown>) => Promise<boolean>;
}) {
  const [colleagues, setColleagues] = useState<
    { id: string; name: string }[] | null
  >(null);
  useEffect(() => {
    if (!item) return;
    api<{ id: string; name: string }[]>(
      `/me/schedules/${item.id}/swap-candidates`,
    )
      .then(setColleagues)
      .catch(() => setColleagues([]));
  }, [item]);
  return (
    <Sheet open={item !== null} onClose={onClose} title="Pedir troca">
      {item && (
        <div className="space-y-3">
          <p className="text-text-secondary">
            Escolha quem tem a mesma função e está livre nesse horário. A pessoa
            aceita e a liderança aprova.
          </p>
          {!colleagues ? (
            <div className="grid place-items-center py-8 text-text-secondary">
              <Spinner />
            </div>
          ) : colleagues.length === 0 ? (
            <p className="footnote text-text-secondary">
              Ninguém livre com essa função. Se não puder servir, use “Não
              posso”.
            </p>
          ) : (
            <ul className="divide-y divide-separator/70">
              {colleagues.map((c) => (
                <li
                  key={c.id}
                  className="flex min-h-[52px] items-center justify-between gap-3 py-2"
                >
                  <span>{c.name}</span>
                  <Button
                    size="small"
                    onClick={async () =>
                      (await act(
                        api(`/me/schedules/${item.id}/swap`, {
                          method: "POST",
                          body: { colleague_id: c.id },
                        }),
                      )) && onClose()
                    }
                  >
                    Pedir
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Sheet>
  );
}

function Unavailability({
  blocks,
  act,
}: {
  blocks: MySchedules["blocks"];
  act: (p: Promise<unknown>) => Promise<boolean>;
}) {
  const [startsOn, setStartsOn] = useState("");
  const [endsOn, setEndsOn] = useState("");
  const [note, setNote] = useState("");
  return (
    <section className="mt-8">
      <h2 className="title-3 px-1">Quando não posso servir</h2>
      <p className="footnote text-text-secondary mt-1 px-1">
        Viagem, trabalho, saúde. Nesses dias a liderança não consegue te
        escalar.
      </p>
      {blocks.length > 0 && (
        <ul className="mt-3 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
          {blocks.map((b) => (
            <li
              key={b.id}
              className="flex min-h-[52px] items-center justify-between gap-3 px-4 py-2"
            >
              <span>
                {shortDate(b.starts_on)} a {shortDate(b.ends_on)}
                {b.note && (
                  <span className="block footnote text-text-secondary">
                    {b.note}
                  </span>
                )}
              </span>
              <Button
                size="small"
                variant="plain"
                className="text-danger"
                onClick={() =>
                  act(api(`/me/availability/${b.id}`, { method: "DELETE" }))
                }
              >
                Apagar
              </Button>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 rounded-card bg-surface p-4 shadow-card space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <TextField
            label="De"
            type="date"
            value={startsOn}
            onChange={(e) => setStartsOn(e.target.value)}
          />
          <TextField
            label="Até"
            type="date"
            value={endsOn}
            min={startsOn || undefined}
            onChange={(e) => setEndsOn(e.target.value)}
          />
        </div>
        <TextField
          label="Motivo (opcional)"
          value={note}
          maxLength={120}
          onChange={(e) => setNote(e.target.value)}
        />
        <Button
          variant="secondary"
          disabled={!startsOn || !endsOn}
          onClick={async () => {
            if (
              await act(
                api("/me/availability", {
                  method: "POST",
                  body: {
                    starts_on: startsOn,
                    ends_on: endsOn,
                    note: note || null,
                  },
                }),
              )
            ) {
              setStartsOn("");
              setEndsOn("");
              setNote("");
            }
          }}
        >
          Adicionar período
        </Button>
      </div>
    </section>
  );
}
