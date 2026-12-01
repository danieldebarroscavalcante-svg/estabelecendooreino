"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { PersonForm } from "@/components/people/person-form";
import { Button } from "@/components/ui/button";
import { CheckField, SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError, can, canChurch } from "@/lib/api";
import type { PersonJourney } from "@/lib/care";
import { age, formatDate, RELATIONS, type CustomField, type Family, type PersonDetail, type PersonSummary, type Status, type TimelineEntry } from "@/lib/people";
import { useSession } from "@/lib/session";

type Tab = "dados" | "familia" | "jornada" | "historia";

export default function PessoaPage() {
  const { id } = useParams<{ id: string }>();
  const { me } = useSession();
  const [person, setPerson] = useState<PersonDetail | null>(null);
  const [setup, setSetup] = useState<{ fields: CustomField[]; statuses: Status[] } | null>(null);
  const [tab, setTab] = useState<Tab>("dados");
  const [error, setError] = useState<string | null>(null);
  const canWrite = canChurch(me, "people.write");

  useEffect(() => {
    Promise.all([api<PersonDetail>(`/people/${id}`), api<CustomField[]>("/people/fields"), api<Status[]>("/people/statuses")])
      .then(([p, fields, statuses]) => {
        setPerson(p);
        setSetup({ fields, statuses });
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [id]);

  return (
    <>
      <Link href="/painel/pessoas" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Pessoas
      </Link>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!person || !setup ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <h1 className="title-large mt-2">{person.social_name || person.full_name}</h1>
          <p className="text-text-secondary mt-1">
            {person.status}
            {person.birth_date && ` · ${age(person.birth_date)} anos`}
            {person.has_account ? " · usa o app" : " · sem acesso ao app"}
          </p>
          {canChurch(me, "secretariat.write") && person.has_account && <CardReissue personId={person.id} />}
          <div className="mt-6 max-w-lg">
            <Segmented<Tab>
              label="Seções da ficha"
              value={tab}
              onChange={setTab}
              options={[
                { value: "dados", label: "Dados" },
                { value: "familia", label: "Família" },
                ...(can(me, "journey.read") ? [{ value: "jornada" as Tab, label: "Jornada" }] : []),
                { value: "historia", label: "Linha do tempo" },
              ]}
            />
          </div>
          <div className="mt-8">
            {tab === "dados" &&
              (canWrite ? (
                <PersonForm
                  key={person.id}
                  person={person}
                  mode="staff"
                  fields={setup.fields}
                  statuses={setup.statuses}
                  onSubmit={async (body) => setPerson(await api<PersonDetail>(`/people/${id}`, { method: "PATCH", body }))}
                />
              ) : (
                <ReadOnly person={person} fields={setup.fields} />
              ))}
            {tab === "familia" && <FamilyTab personId={id} canWrite={canWrite} />}
            {tab === "jornada" && <JourneyTab personId={id} />}
            {tab === "historia" && <TimelineTab personId={id} />}
          </div>
        </>
      )}
    </>
  );
}

function ReadOnly({ person, fields }: { person: PersonDetail; fields: CustomField[] }) {
  const rows: [string, string | null][] = [
    ["Nome completo", person.full_name],
    ["Apelido", person.nickname],
    ["Nascimento", formatDate(person.birth_date)],
    ["E-mail", person.email],
    ["Celular", person.phone],
    ["Endereço", [person.street, person.number, person.district, person.city, person.state].filter(Boolean).join(", ")],
    ["Batismo", formatDate(person.baptism_date)],
    ["Membro desde", formatDate(person.membership_date)],
    ...fields.map((f): [string, string | null] => [f.label, person.custom_fields[f.key] == null ? null : String(person.custom_fields[f.key])]),
  ];
  return (
    <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="footnote text-text-secondary">{label}</dt>
          <dd>{value || "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

function FamilyTab({ personId, canWrite }: { personId: string; canWrite: boolean }) {
  const [families, setFamilies] = useState<Family[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState<Family | null>(null);

  const load = useCallback(() => api<Family[]>(`/people/${personId}/families`).then(setFamilies), [personId]);

  useEffect(() => {
    load().catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [load]);

  async function act(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  if (!families) return error ? <Notice tone="error" title={error} /> : <Spinner size={24} />;
  return (
    <div className="space-y-6">
      {error && <Notice tone="error" title={error} />}
      {families.length === 0 && <p className="text-text-secondary">Esta pessoa ainda não está em nenhuma família.</p>}
      {families.map((family) => (
        <section key={family.id} className="rounded-card bg-surface p-4 shadow-card">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="title-3">{family.name}</h2>
            {canWrite && (
              <Button size="small" variant="secondary" onClick={() => setAdding(family)}>
                Adicionar pessoa
              </Button>
            )}
          </div>
          <ul className="mt-3 divide-y divide-separator/70">
            {family.members.map((m) => (
              <li key={m.id} className="flex min-h-[52px] items-center justify-between gap-3 py-2">
                <div className="min-w-0">
                  {m.id === personId ? (
                    <span className="font-medium">{m.name}</span>
                  ) : (
                    <Link href={`/painel/pessoas/${m.id}`} className="font-medium hover:underline underline-offset-4">
                      {m.name}
                    </Link>
                  )}
                  <span className="block footnote text-text-secondary">
                    {m.relation_label}
                    {m.birth_date && ` · ${age(m.birth_date)} anos`}
                  </span>
                </div>
                {canWrite && (
                  <Button size="small" variant="plain" className="text-danger" onClick={() => act(api(`/people/households/${family.id}/members/${m.id}`, { method: "DELETE" }))}>
                    Tirar
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {canWrite && (
        <Button variant="secondary" onClick={() => act(api(`/people/${personId}/families`, { method: "POST", body: {} }))}>
          <Icon name="plus" size={18} />
          Começar uma família com esta pessoa
        </Button>
      )}
      <AddMemberSheet family={adding} onClose={() => setAdding(null)} onDone={load} />
    </div>
  );
}

function AddMemberSheet({ family, onClose, onDone }: { family: Family | null; onClose: () => void; onDone: () => Promise<unknown> }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PersonSummary[]>([]);
  const [chosen, setChosen] = useState<PersonSummary | null>(null);
  const [relation, setRelation] = useState("filho");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!family || query.trim().length < 2) return;
    const timer = setTimeout(() => {
      api<{ items: PersonSummary[] }>(`/people?q=${encodeURIComponent(query)}&limit=10`)
        .then((r) => setResults(r.items))
        .catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query, family]);

  function close() {
    setQuery("");
    setResults([]);
    setChosen(null);
    setRelation("filho");
    setConsent(false);
    setError(null);
    onClose();
  }

  const childAge = age(chosen?.birth_date);
  const needsConsent = relation === "filho" ? childAge === null || childAge < 18 : childAge !== null && childAge < 18;

  async function submit() {
    if (!family || !chosen) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/people/households/${family.id}/members`, { method: "POST", body: { person_id: chosen.id, relation, guardian_consent: consent } });
      await onDone();
      close();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível adicionar.");
    } finally {
      setBusy(false);
    }
  }

  const visible = query.trim().length < 2 ? [] : results.filter((r) => !family?.members.some((m) => m.id === r.id));

  return (
    <Sheet open={!!family} onClose={close} title={family ? `Adicionar à ${family.name}` : "Adicionar"}>
      {!chosen ? (
        <>
          <SearchField value={query} onChange={setQuery} placeholder="Nome da pessoa já cadastrada" label="Buscar pessoa" />
          <ul className="mt-3 divide-y divide-separator/70">
            {visible.map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => setChosen(p)} className="w-full min-h-[52px] rounded-[10px] px-1 py-2 text-left hover:bg-fill">
                  <span className="block">{p.name}</span>
                  <span className="block footnote text-text-secondary">
                    {p.status}
                    {p.birth_date && ` · ${age(p.birth_date)} anos`}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <p className="footnote text-text-secondary mt-4">Não achou? Cadastre a pessoa em Pessoas → Nova pessoa e volte aqui.</p>
        </>
      ) : (
        <div className="space-y-5">
          <p className="headline">{chosen.name}</p>
          <SelectField label="Parentesco" value={relation} onChange={(e) => setRelation(e.target.value)}>
            {RELATIONS.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </SelectField>
          {needsConsent && (
            <CheckField
              label="O responsável autorizou o uso dos dados da criança"
              hint="Exigido pela LGPD (art. 14). O registro fica no nome do responsável da família."
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
            />
          )}
          {error && <Notice tone="error" title={error} />}
          <div className="grid grid-cols-2 gap-2">
            <Button variant="secondary" onClick={() => setChosen(null)}>
              Trocar pessoa
            </Button>
            <Button loading={busy} disabled={needsConsent && !consent} onClick={submit}>
              Adicionar
            </Button>
          </div>
        </div>
      )}
    </Sheet>
  );
}

const KIND_ICON: Record<string, "person" | "people" | "check" | "info" | "heart" | "home" | "calendar"> = {
  cadastro: "person",
  familia: "people",
  situacao: "check",
  jornada: "check",
  cuidado: "heart",
  presenca: "calendar",
  celula: "home",
};

function TimelineTab({ personId }: { personId: string }) {
  const [entries, setEntries] = useState<TimelineEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<TimelineEntry[]>(`/people/${personId}/timeline`)
      .then(setEntries)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [personId]);

  if (error) return <Notice tone="error" title={error} />;
  if (!entries) return <Spinner size={24} />;
  return (
    <>
      <ol className="relative space-y-5 border-l-2 border-separator pl-6">
        {entries.map((e) => (
          <li key={e.id} className="relative">
            <span className="absolute -left-[37px] grid h-6 w-6 place-items-center rounded-full bg-surface text-accent-text ring-2 ring-separator">
              <Icon name={KIND_ICON[e.kind] ?? "info"} size={14} />
            </span>
            <p>{e.title}</p>
            <p className="footnote text-text-secondary">
              {new Date(e.occurred_at).toLocaleString("pt-BR", { dateStyle: "long", timeStyle: "short" })}
              {e.sensitivity === "pastoral" && " · pastoral"}
            </p>
          </li>
        ))}
      </ol>
      <p className="footnote text-text-secondary mt-8">Presenças, MER HOME, ministérios, escalas e eventos entram aqui conforme os próximos marcos ficam prontos.</p>
    </>
  );
}

function CardReissue({ personId }: { personId: string }) {
  const [issuedAt, setIssuedAt] = useState<string | null | undefined>(undefined);
  const [done, setDone] = useState(false);

  useEffect(() => {
    api<{ issued_at: string | null }>(`/cards/${personId}`)
      .then((r) => setIssuedAt(r.issued_at))
      .catch(() => setIssuedAt(null));
  }, [personId]);

  async function reissue() {
    if (!window.confirm("Emitir uma carteirinha nova? O QR atual deixa de valer na hora (use em caso de celular perdido ou print compartilhado).")) return;
    const r = await api<{ issued_at: string }>(`/cards/${personId}/reissue`, { method: "POST" });
    setIssuedAt(r.issued_at);
    setDone(true);
  }

  if (issuedAt === undefined) return null;
  return (
    <p className="footnote text-text-secondary mt-2">
      Carteirinha: {issuedAt ? `emitida em ${new Date(issuedAt).toLocaleDateString("pt-BR")}` : "ainda não aberta no app"}
      {issuedAt && !done && (
        <button type="button" onClick={reissue} className="ml-2 text-accent-text underline-offset-4 hover:underline">
          Emitir nova
        </button>
      )}
      {done && <span className="ml-2 text-success">nova carteirinha emitida</span>}
    </p>
  );
}

function JourneyTab({ personId }: { personId: string }) {
  const [data, setData] = useState<PersonJourney | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api<PersonJourney>(`/care/people/${personId}/journey`).then(setData), [personId]);
  useEffect(() => {
    load().catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [load]);

  async function act(promise: Promise<unknown>) {
    setError(null);
    try {
      await promise;
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível concluir.");
    }
  }

  if (error) return <Notice tone="error" title={error} />;
  if (!data) return <Spinner size={24} />;
  return (
    <div className="space-y-5">
      {data.enrollments.length === 0 && <p className="text-text-secondary">Esta pessoa ainda não está em nenhuma trilha. Visitantes novos entram na trilha Conexão sozinhos.</p>}
      {data.enrollments.map((e) => (
        <section key={e.id} className="rounded-card bg-surface p-5 shadow-card">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="title-3">{e.track}</h2>
            <span className="footnote text-text-secondary">
              {e.status === "concluido" ? "Concluída" : e.status === "encerrado" ? "Encerrada" : "Em andamento"} · desde {new Date(e.started_at).toLocaleDateString("pt-BR")}
            </span>
          </div>
          <ol className="mt-3 space-y-2">
            {e.steps.map((s, i) => (
              <li key={s.id} className="flex items-center gap-3">
                <button
                  type="button"
                  role="checkbox"
                  aria-checked={!!s.done_at}
                  aria-label={s.name}
                  disabled={!data.can_edit}
                  onClick={() => act(api(`/care/enrollments/${e.id}/steps/${s.id}`, { method: s.done_at ? "DELETE" : "POST" }))}
                  className={`grid h-7 w-7 shrink-0 place-items-center rounded-full border-2 disabled:cursor-default ${s.done_at ? "border-accent bg-accent text-on-accent" : "border-separator"}`}
                >
                  {s.done_at ? <Icon name="check" size={16} strokeWidth={2.6} /> : <span className="caption text-text-secondary">{i + 1}</span>}
                </button>
                <div className="min-w-0">
                  <p className={s.done_at ? undefined : "text-text-secondary"}>{s.name}</p>
                  <p className="footnote text-text-secondary">
                    {s.done_at ? `${s.automatic ? "Automático" : "Marcado"} em ${new Date(s.done_at).toLocaleDateString("pt-BR")}` : s.completion_label}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </section>
      ))}
      {data.can_edit && data.available_tracks.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {data.available_tracks.map((t) => (
            <Button key={t.id} size="small" variant="secondary" onClick={() => act(api(`/care/people/${personId}/enroll`, { method: "POST", body: { track_id: t.id } }))}>
              Começar a trilha {t.name}
            </Button>
          ))}
        </div>
      )}
    </div>
  );
}
