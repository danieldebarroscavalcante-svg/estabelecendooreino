"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  CheckField,
  SelectField,
  TextArea,
  TextField,
} from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import {
  dateShort,
  type Devotional,
  type MessageFull,
  type MessageSummary,
  type PlanSummary,
} from "@/lib/content";

type Tab = "mensagens" | "devocionais" | "planos";
const TABS: { value: Tab; label: string }[] = [
  { value: "mensagens", label: "Mensagens" },
  { value: "devocionais", label: "Devocionais" },
  { value: "planos", label: "Planos de leitura" },
];

const today = () =>
  new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" });

/** Content: publish messages, schedule devotionals and write reading plans (F1-35, F1-36, F1-38). */
export default function ConteudoPainelPage() {
  const [tab, setTab] = useState<Tab>("mensagens");
  return (
    <>
      <h1 className="title-large">Conteúdo</h1>
      <p className="text-text-secondary mt-1">
        Mensagens, devocionais e planos de leitura que aparecem no app. A
        passagem abre na NVI pela YouVersion e, quando a licença estiver ligada,
        também aparece o texto da NVI dentro do app.
      </p>
      <div
        role="tablist"
        aria-label="Tipo de conteúdo"
        className="-mx-4 mt-6 flex gap-1.5 overflow-x-auto px-4 pb-1"
      >
        {TABS.map((t) => (
          <button
            key={t.value}
            type="button"
            role="tab"
            aria-selected={tab === t.value}
            onClick={() => setTab(t.value)}
            className={cn(
              "min-h-[40px] shrink-0 whitespace-nowrap rounded-full px-4",
              tab === t.value
                ? "bg-text text-bg font-semibold"
                : "bg-fill text-text",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div className="mt-6">
        {tab === "mensagens" && <Messages />}
        {tab === "devocionais" && <Devotionals />}
        {tab === "planos" && <Plans />}
      </div>
    </>
  );
}

function Messages() {
  const [data, setData] = useState<{
    messages: MessageSummary[];
    series: { id: string; title: string }[];
  } | null>(null);
  const [editing, setEditing] = useState<MessageFull | "new" | null>(null);
  const load = useCallback(
    () =>
      api<{
        messages: MessageSummary[];
        series: { id: string; title: string }[];
      }>("/content/admin/messages")
        .then(setData)
        .catch(() => setData({ messages: [], series: [] })),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);
  if (!data) return <Spinner />;
  return (
    <section>
      <Button onClick={() => setEditing("new")}>
        <Icon name="plus" size={18} />
        Nova mensagem
      </Button>
      <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {data.messages.map((m) => (
          <li
            key={m.id}
            className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
          >
            <span className="min-w-0">
              <span className="block font-medium">
                {m.title}
                {!m.is_published && (
                  <span className="ml-2 rounded-full bg-fill px-2 py-0.5 footnote">
                    rascunho
                  </span>
                )}
              </span>
              <span className="block footnote text-text-secondary">
                {dateShort(m.preached_on)}
                {m.preacher && ` · ${m.preacher}`}
                {m.series && ` · ${m.series.title}`}
              </span>
            </span>
            <Button
              size="small"
              variant="secondary"
              onClick={() =>
                api<MessageFull>(`/content/messages/${m.id}`).then(setEditing)
              }
            >
              Editar
            </Button>
          </li>
        ))}
        {data.messages.length === 0 && (
          <li className="px-4 py-8 text-center text-text-secondary">
            Nenhuma mensagem ainda.
          </li>
        )}
      </ul>
      <MessageSheet
        message={editing}
        series={data.series}
        onClose={() => setEditing(null)}
        onSaved={async () => {
          setEditing(null);
          await load();
        }}
      />
    </section>
  );
}

function MessageSheet({
  message,
  series,
  onClose,
  onSaved,
}: {
  message: MessageFull | "new" | null;
  series: { id: string; title: string }[];
  onClose: () => void;
  onSaved: () => Promise<unknown>;
}) {
  const existing = message && message !== "new" ? message : null;
  return (
    <Sheet
      open={message !== null}
      onClose={onClose}
      title={existing ? "Editar mensagem" : "Nova mensagem"}
    >
      {message !== null && (
        <MessageForm
          key={existing?.id ?? "new"}
          existing={existing}
          series={series}
          onSaved={onSaved}
        />
      )}
    </Sheet>
  );
}

function MessageForm({
  existing,
  series,
  onSaved,
}: {
  existing: MessageFull | null;
  series: { id: string; title: string }[];
  onSaved: () => Promise<unknown>;
}) {
  const [f, setF] = useState({
    title: existing?.title ?? "",
    preacher: existing?.preacher ?? "",
    preached_on: existing?.preached_on ?? today(),
    youtube_url: existing?.youtube_url ?? "",
    audio_url: existing?.audio_url ?? "",
    outline: existing?.outline ?? "",
    references: (existing?.raw_references ?? []).join("\n"),
    series_id: existing?.series?.id ?? "",
    is_published: existing?.is_published ?? true,
  });
  const [newSeries, setNewSeries] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      let seriesId = f.series_id || null;
      if (newSeries.trim().length >= 2)
        seriesId = (
          await api<{ id: string }>("/content/series", {
            method: "POST",
            body: { title: newSeries },
          })
        ).id;
      const body = {
        ...f,
        series_id: seriesId,
        references: f.references
          .split("\n")
          .map((r) => r.trim())
          .filter(Boolean),
      };
      if (existing)
        await api(`/content/messages/${existing.id}`, {
          method: "PATCH",
          body,
        });
      else await api("/content/messages", { method: "POST", body });
      await onSaved();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <TextField
        label="Título"
        value={f.title}
        onChange={(e) => setF({ ...f, title: e.target.value })}
      />
      <div className="grid grid-cols-2 gap-3">
        <TextField
          label="Pregador"
          value={f.preacher}
          onChange={(e) => setF({ ...f, preacher: e.target.value })}
        />
        <TextField
          label="Data"
          type="date"
          value={f.preached_on}
          onChange={(e) => setF({ ...f, preached_on: e.target.value })}
        />
      </div>
      <TextField
        label="Vídeo (YouTube)"
        hint="Cole o link do vídeo"
        placeholder="https://"
        value={f.youtube_url}
        onChange={(e) => setF({ ...f, youtube_url: e.target.value })}
      />
      <TextField
        label="Áudio"
        hint="Link do arquivo de áudio. O envio de arquivos chega com o armazenamento."
        placeholder="https://"
        value={f.audio_url}
        onChange={(e) => setF({ ...f, audio_url: e.target.value })}
      />
      <TextArea
        label="Passagens"
        hint="Uma por linha. Ex.: João 3.16-21"
        value={f.references}
        onChange={(e) => setF({ ...f, references: e.target.value })}
      />
      <TextArea
        label="Esboço"
        hint="Deixe uma linha em branco entre os blocos."
        value={f.outline}
        onChange={(e) => setF({ ...f, outline: e.target.value })}
      />
      <SelectField
        label="Série"
        value={f.series_id}
        onChange={(e) => setF({ ...f, series_id: e.target.value })}
      >
        <option value="">Sem série</option>
        {series.map((s) => (
          <option key={s.id} value={s.id}>
            {s.title}
          </option>
        ))}
      </SelectField>
      <TextField
        label="Ou crie uma série nova"
        value={newSeries}
        onChange={(e) => setNewSeries(e.target.value)}
      />
      <CheckField
        label="Publicada"
        hint="Desmarque para guardar como rascunho."
        checked={f.is_published}
        onChange={(e) => setF({ ...f, is_published: e.target.checked })}
      />
      {error && <Notice tone="error" title={error} />}
      <div className="flex gap-2">
        <Button
          loading={busy}
          disabled={f.title.trim().length < 3}
          onClick={save}
        >
          Salvar
        </Button>
        {existing && (
          <Button
            variant="plain"
            className="text-danger"
            onClick={async () => {
              if (
                !window.confirm(
                  "Apagar esta mensagem? As anotações das pessoas nela também somem.",
                )
              )
                return;
              await api(`/content/messages/${existing.id}`, {
                method: "DELETE",
              }).catch(() => undefined);
              await onSaved();
            }}
          >
            Apagar
          </Button>
        )}
      </div>
    </div>
  );
}

function Devotionals() {
  const [items, setItems] = useState<Devotional[] | null>(null);
  const [editing, setEditing] = useState<Devotional | "new" | null>(null);
  const load = useCallback(
    () =>
      api<Devotional[]>("/content/admin/devotionals")
        .then(setItems)
        .catch(() => setItems([])),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);
  if (!items) return <Spinner />;
  return (
    <section>
      <p className="text-text-secondary">
        Cada devocional aparece no início do app no dia marcado. Aqui estão os
        de hoje em diante.
      </p>
      <Button className="mt-3" onClick={() => setEditing("new")}>
        <Icon name="plus" size={18} />
        Novo devocional
      </Button>
      <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {items.map((d) => (
          <li
            key={d.id}
            className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
          >
            <span className="min-w-0">
              <span className="block font-medium">{d.title}</span>
              <span className="block footnote text-text-secondary">
                {dateShort(d.publish_on)}
                {d.reference && ` · ${d.reference}`}
              </span>
            </span>
            <Button
              size="small"
              variant="secondary"
              onClick={() => setEditing(d)}
            >
              Editar
            </Button>
          </li>
        ))}
        {items.length === 0 && (
          <li className="px-4 py-8 text-center text-text-secondary">
            Nenhum devocional agendado.
          </li>
        )}
      </ul>
      <Sheet
        open={editing !== null}
        onClose={() => setEditing(null)}
        title={
          editing && editing !== "new" ? "Editar devocional" : "Novo devocional"
        }
      >
        {editing !== null && (
          <DevotionalForm
            key={editing === "new" ? "new" : editing.id}
            existing={editing === "new" ? null : editing}
            onSaved={async () => {
              setEditing(null);
              await load();
            }}
          />
        )}
      </Sheet>
    </section>
  );
}

function DevotionalForm({
  existing,
  onSaved,
}: {
  existing: Devotional | null;
  onSaved: () => Promise<unknown>;
}) {
  const [f, setF] = useState({
    publish_on: existing?.publish_on ?? today(),
    title: existing?.title ?? "",
    reference: existing?.reference ?? "",
    author: existing?.author ?? "",
    body: existing?.body ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="space-y-4">
      <TextField
        label="Aparece no dia"
        type="date"
        value={f.publish_on}
        onChange={(e) => setF({ ...f, publish_on: e.target.value })}
      />
      <TextField
        label="Título"
        value={f.title}
        onChange={(e) => setF({ ...f, title: e.target.value })}
      />
      <TextField
        label="Passagem"
        hint="Opcional. Ex.: Salmos 23"
        value={f.reference}
        onChange={(e) => setF({ ...f, reference: e.target.value })}
      />
      <TextArea
        label="Texto"
        hint="Deixe uma linha em branco entre parágrafos."
        value={f.body}
        onChange={(e) => setF({ ...f, body: e.target.value })}
        className="[&_textarea]:min-h-[200px]"
      />
      <TextField
        label="Autor"
        hint="Opcional"
        value={f.author}
        onChange={(e) => setF({ ...f, author: e.target.value })}
      />
      {error && <Notice tone="error" title={error} />}
      <div className="flex gap-2">
        <Button
          disabled={f.title.trim().length < 3 || f.body.trim().length < 10}
          onClick={async () => {
            setError(null);
            try {
              if (existing)
                await api(`/content/devotionals/${existing.id}`, {
                  method: "PATCH",
                  body: f,
                });
              else
                await api("/content/devotionals", { method: "POST", body: f });
              await onSaved();
            } catch (e) {
              setError(
                e instanceof ApiError ? e.message : "Não foi possível salvar.",
              );
            }
          }}
        >
          Salvar
        </Button>
        {existing && (
          <Button
            variant="plain"
            className="text-danger"
            onClick={async () => {
              if (!window.confirm("Apagar este devocional?")) return;
              await api(`/content/devotionals/${existing.id}`, {
                method: "DELETE",
              }).catch(() => undefined);
              await onSaved();
            }}
          >
            Apagar
          </Button>
        )}
      </div>
    </div>
  );
}

function Plans() {
  const [items, setItems] = useState<PlanSummary[] | null>(null);
  const [editing, setEditing] = useState<{
    plan: PlanSummary | null;
    days: string;
  } | null>(null);
  const load = useCallback(
    () =>
      api<PlanSummary[]>("/content/admin/plans")
        .then(setItems)
        .catch(() => setItems([])),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function edit(plan: PlanSummary) {
    const detail = await api<{ days: { raw_references: string[] }[] }>(
      `/content/plans/${plan.id}`,
    );
    setEditing({
      plan,
      days: detail.days.map((d) => d.raw_references.join("; ")).join("\n"),
    });
  }

  if (!items) return <Spinner />;
  return (
    <section>
      <p className="text-text-secondary">
        Um plano é uma lista de dias; cada dia tem uma ou mais passagens. As
        pessoas escolhem um plano e vão marcando o que leram.
      </p>
      <Button
        className="mt-3"
        onClick={() => setEditing({ plan: null, days: "" })}
      >
        <Icon name="plus" size={18} />
        Novo plano
      </Button>
      <ul className="mt-4 divide-y divide-separator/70 rounded-card bg-surface shadow-card">
        {items.map((p) => (
          <li
            key={p.id}
            className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
          >
            <span className="min-w-0">
              <span className="block font-medium">
                {p.title}
                {!p.is_active && (
                  <span className="ml-2 rounded-full bg-fill px-2 py-0.5 footnote">
                    desligado
                  </span>
                )}
              </span>
              <span className="block footnote text-text-secondary">
                {p.total_days} dias
              </span>
            </span>
            <Button size="small" variant="secondary" onClick={() => edit(p)}>
              Editar
            </Button>
          </li>
        ))}
        {items.length === 0 && (
          <li className="px-4 py-8 text-center text-text-secondary">
            Nenhum plano ainda.
          </li>
        )}
      </ul>
      <Sheet
        open={editing !== null}
        onClose={() => setEditing(null)}
        title={editing?.plan ? "Editar plano" : "Novo plano"}
      >
        {editing && (
          <PlanForm
            key={editing.plan?.id ?? "new"}
            plan={editing.plan}
            days={editing.days}
            onSaved={async () => {
              setEditing(null);
              await load();
            }}
          />
        )}
      </Sheet>
    </section>
  );
}

function PlanForm({
  plan,
  days,
  onSaved,
}: {
  plan: PlanSummary | null;
  days: string;
  onSaved: () => Promise<unknown>;
}) {
  const [f, setF] = useState({
    title: plan?.title ?? "",
    description: plan?.description ?? "",
    is_active: plan?.is_active ?? true,
  });
  const [text, setText] = useState(days);
  const [error, setError] = useState<string | null>(null);
  const parsed = text
    .split("\n")
    .map((line) =>
      line
        .split(";")
        .map((r) => r.trim())
        .filter(Boolean),
    )
    .filter((d) => d.length > 0);

  return (
    <div className="space-y-4">
      <TextField
        label="Nome do plano"
        value={f.title}
        onChange={(e) => setF({ ...f, title: e.target.value })}
      />
      <TextField
        label="Descrição"
        hint="Opcional"
        value={f.description}
        onChange={(e) => setF({ ...f, description: e.target.value })}
      />
      <TextArea
        label="Dias"
        hint="Uma linha por dia. Com mais de uma passagem no dia, separe com ponto e vírgula. Ex.: Salmos 2; Salmos 3"
        value={text}
        onChange={(e) => setText(e.target.value)}
        className="[&_textarea]:min-h-[220px] [&_textarea]:font-mono"
      />
      <p className="footnote text-text-secondary">{parsed.length} dia(s)</p>
      <CheckField
        label="Disponível no app"
        checked={f.is_active}
        onChange={(e) => setF({ ...f, is_active: e.target.checked })}
      />
      {error && <Notice tone="error" title={error} />}
      <Button
        disabled={f.title.trim().length < 3 || parsed.length === 0}
        onClick={async () => {
          setError(null);
          try {
            const saved = plan
              ? await api<PlanSummary>(`/content/plans/${plan.id}`, {
                  method: "PATCH",
                  body: f,
                })
              : await api<PlanSummary>("/content/plans", {
                  method: "POST",
                  body: f,
                });
            await api(`/content/plans/${saved.id}/days`, {
              method: "PUT",
              body: { days: parsed },
            });
            await onSaved();
          } catch (e) {
            setError(
              e instanceof ApiError ? e.message : "Não foi possível salvar.",
            );
          }
        }}
      >
        Salvar
      </Button>
    </div>
  );
}
