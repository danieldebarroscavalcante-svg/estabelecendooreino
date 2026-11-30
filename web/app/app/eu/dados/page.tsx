"use client";

import { useEffect, useState } from "react";

import { PersonForm } from "@/components/people/person-form";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import type { CustomField, PersonDetail } from "@/lib/people";

export default function MeusDadosPage() {
  const [data, setData] = useState<{ person: PersonDetail; fields: CustomField[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<PersonDetail>("/me/profile"), api<CustomField[]>("/people/fields")])
      .then(([person, fields]) => setData({ person, fields }))
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, []);

  return (
    <>
      <NavBar title="Meus dados" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle subtitle="Mantenha seus dados em dia para a igreja falar com você.">Meus dados</LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {!data ? (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        ) : (
          <div className="mt-4">
            <PersonForm person={data.person} fields={data.fields} mode="self" onSubmit={async (body) => void (await api("/me/profile", { method: "PATCH", body }))} />
          </div>
        )}
      </main>
    </>
  );
}
