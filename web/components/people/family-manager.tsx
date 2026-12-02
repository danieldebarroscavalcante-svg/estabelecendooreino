"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { CheckField, SelectField, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { List, ListButton, ListLink, ListRow } from "@/components/ui/list";
import { Notice } from "@/components/ui/notice";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { age, GENDERS, type Family } from "@/lib/people";

// Adults (spouse and others) have their own account; here only minors under the person's care are added.
const ADD_RELATIONS = [
  { value: "filho", label: "Filho ou filha" },
  { value: "outro", label: "Outro menor sob minha responsabilidade" },
];

/** Families of the signed-in person, with adding, editing and removing relatives. */
export function FamilyManager() {
  const [families, setFamilies] = useState<Family[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState<string | null | undefined>(undefined);

  const load = useCallback(
    () => api<Family[]>("/me/family").then(setFamilies),
    [],
  );
  useEffect(() => {
    load().catch((e) =>
      setError(
        e instanceof ApiError ? e.message : "Não foi possível carregar.",
      ),
    );
  }, [load]);

  async function remove(
    family: Family,
    memberId: string,
    name: string,
    self: boolean,
  ) {
    const question = self
      ? `Sair da ${family.name}?`
      : `Tirar ${name} da ${family.name}? O cadastro dela continua na igreja.`;
    if (!window.confirm(question)) return;
    setError(null);
    try {
      setFamilies(
        await api<Family[]>(`/me/family/${family.id}/members/${memberId}`, {
          method: "DELETE",
        }),
      );
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Não foi possível concluir.",
      );
    }
  }

  const managed = families?.some((f) => f.manages) ?? false;

  return (
    <>
      {error && <Notice tone="error" title={error} className="mt-4" />}
      {!families ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          {families.map((family) => (
            <List
              key={family.id}
              header={family.name}
              footer={
                family.manages
                  ? "Filhos sem e-mail próprio são cuidados por você. Quem usa o app edita os próprios dados."
                  : undefined
              }
            >
              {family.members.map((m) => {
                const subtitle = `${m.relation_label}${m.birth_date ? ` · ${age(m.birth_date)} anos` : ""}${m.has_account ? " · usa o app" : ""}`;
                const self = m.is_you;
                return m.editable && !m.has_account ? (
                  <ListLink
                    key={m.id}
                    href={`/app/eu/familia/${m.id}`}
                    title={m.name}
                    subtitle={subtitle}
                    leading={<Icon name="person" />}
                  />
                ) : (
                  <ListRow
                    key={m.id}
                    title={self ? `${m.name} (você)` : m.name}
                    subtitle={subtitle}
                    leading={<Icon name="person" />}
                    trailing={
                      family.manages || self ? (
                        <button
                          type="button"
                          className="min-h-[44px] px-2 text-danger footnote"
                          onClick={() => remove(family, m.id, m.name, self)}
                        >
                          {self ? "Sair" : "Tirar"}
                        </button>
                      ) : undefined
                    }
                  />
                );
              })}
              {family.manages && (
                <ListButton
                  title="Adicionar familiar"
                  onClick={() => setAdding(family.id)}
                  leading={<Icon name="plus" />}
                />
              )}
            </List>
          ))}
          {!managed && (
            <div className="mt-6 rounded-card bg-surface p-6 text-center shadow-card">
              <Icon
                name="people"
                size={36}
                className="mx-auto text-accent-text"
              />
              <p className="headline mt-3">
                {families.length
                  ? "Cadastre a sua família"
                  : "Sua família ainda não está cadastrada"}
              </p>
              <p className="footnote text-text-secondary mt-1">
                Comece pelo cônjuge ou pelos filhos. Você fica como responsável.
              </p>
              <Button className="mt-4" onClick={() => setAdding(null)}>
                Adicionar familiar
              </Button>
            </div>
          )}
        </>
      )}
      <AddRelativeSheet
        household={adding}
        onClose={() => setAdding(undefined)}
        onDone={(f) => setFamilies(f)}
      />
    </>
  );
}

function AddRelativeSheet({
  household,
  onClose,
  onDone,
}: {
  household: string | null | undefined;
  onClose: () => void;
  onDone: (families: Family[]) => void;
}) {
  const [name, setName] = useState("");
  const [relation, setRelation] = useState("filho");
  const [birth, setBirth] = useState("");
  const [gender, setGender] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function close() {
    setName("");
    setRelation("filho");
    setBirth("");
    setGender("");
    setConsent(false);
    setError(null);
    onClose();
  }

  const years = age(birth || null);
  const isChild =
    (relation === "filho" && !birth) || (years !== null && years < 18);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const query = household ? `?household=${household}` : "";
      const body = {
        full_name: name,
        relation,
        birth_date: birth || null,
        gender: gender || null,
        guardian_consent: consent,
      };
      onDone(
        await api<Family[]>(`/me/family/members${query}`, {
          method: "POST",
          body,
        }),
      );
      close();
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Não foi possível adicionar.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet
      open={household !== undefined}
      onClose={close}
      title="Adicionar familiar"
    >
      <div className="space-y-5">
        <SelectField
          label="Parentesco"
          value={relation}
          onChange={(e) => setRelation(e.target.value)}
        >
          {ADD_RELATIONS.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </SelectField>
        <TextField
          label="Nome completo"
          value={name}
          onChange={(e) => setName(e.target.value)}
          autoComplete="off"
        />
        <div className="grid grid-cols-2 gap-3">
          <TextField
            label="Nascimento"
            type="date"
            value={birth}
            onChange={(e) => setBirth(e.target.value)}
          />
          <SelectField
            label="Gênero"
            value={gender}
            onChange={(e) => setGender(e.target.value)}
          >
            <option value="">Não informar</option>
            {GENDERS.map((g) => (
              <option key={g.value} value={g.value}>
                {g.label}
              </option>
            ))}
          </SelectField>
        </div>
        {isChild && (
          <CheckField
            label="Sou responsável por esta criança e autorizo a igreja a guardar os dados dela"
            hint="Exigido pela LGPD (art. 14). Os dados são usados só no MER KIDS, em eventos e no cadastro da família."
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
          />
        )}
        {!isChild && (relation === "outro" || birth) && <Notice tone="warning" title="Só menores de 18 anos entram aqui. Informe a data de nascimento." />}
        <p className="footnote text-text-secondary">
          Cônjuge e outros adultos precisam ter a própria conta: peça para entrarem no app com o próprio e-mail.
        </p>
        {error && <Notice tone="error" title={error} />}
        <Button
          block
          size="large"
          loading={busy}
          disabled={name.trim().length < 3 || !isChild || (isChild && !consent)}
          onClick={submit}
        >
          Adicionar
        </Button>
      </div>
    </Sheet>
  );
}
