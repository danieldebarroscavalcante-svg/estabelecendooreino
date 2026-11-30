"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PersonForm } from "@/components/people/person-form";
import { Icon } from "@/components/ui/icon";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import type { CustomField, PersonDetail, Status } from "@/lib/people";

export default function NovaPessoaPage() {
  const router = useRouter();
  const [setup, setSetup] = useState<{ fields: CustomField[]; statuses: Status[] } | null>(null);

  useEffect(() => {
    Promise.all([api<CustomField[]>("/people/fields"), api<Status[]>("/people/statuses")]).then(([fields, statuses]) => setSetup({ fields, statuses }));
  }, []);

  return (
    <>
      <Link href="/painel/pessoas" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Pessoas
      </Link>
      <h1 className="title-large mt-2 mb-6">Nova pessoa</h1>
      {!setup ? (
        <div className="grid place-items-center py-16 text-text-secondary">
          <Spinner size={28} />
        </div>
      ) : (
        <PersonForm
          person={null}
          mode="staff"
          fields={setup.fields}
          statuses={setup.statuses}
          submitLabel="Cadastrar"
          onSubmit={async (body) => {
            const created = await api<PersonDetail>("/people", { method: "POST", body });
            router.replace(`/painel/pessoas/${created.id}`);
          }}
        />
      )}
    </>
  );
}
