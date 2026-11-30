"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { PersonForm } from "@/components/people/person-form";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import type { CustomField, PersonDetail } from "@/lib/people";

export default function FamiliarPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<{ person: PersonDetail; fields: CustomField[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<PersonDetail>(`/me/family/members/${id}`), api<CustomField[]>("/people/fields")])
      .then(([person, fields]) => setData({ person, fields }))
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar."));
  }, [id]);

  return (
    <>
      <NavBar title={data?.person.full_name ?? "Familiar"} back={{ href: "/app/eu/familia", label: "Família" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle>{data?.person.full_name ?? "Familiar"}</LargeTitle>
        {error && <Notice tone="error" title={error} className="mt-4" />}
        {data ? (
          <div className="mt-4">
            <PersonForm person={data.person} fields={data.fields} mode="family" onSubmit={async (body) => void (await api(`/me/family/members/${id}`, { method: "PATCH", body }))} />
          </div>
        ) : (
          !error && (
            <div className="grid place-items-center py-16 text-text-secondary">
              <Spinner size={28} />
            </div>
          )
        )}
      </main>
    </>
  );
}
