"use client";

import { useEffect, useState } from "react";

import { CheckinCard } from "@/components/services/checkin-card";
import { Icon } from "@/components/ui/icon";
import { List, ListLink, ListRow } from "@/components/ui/list";
import { LargeTitle } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { dayLabel, groupByDay, time, type ServiceItem } from "@/lib/services";

export default function AgendaPage() {
  const [items, setItems] = useState<ServiceItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<ServiceItem[]>("/services?days=28")
      .then(setItems)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar a agenda."));
  }, []);

  return (
    <main className="mx-auto max-w-xl px-4 pb-6">
      <LargeTitle subtitle="Cultos das próximas semanas. Escalas e eventos chegam nos próximos marcos.">Agenda</LargeTitle>
      <CheckinCard />
      {error && <Notice tone="error" title={error} className="mt-4" />}
      {!items ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : items.length === 0 ? (
        <p className="mt-8 text-center text-text-secondary">Nenhum culto marcado nas próximas semanas.</p>
      ) : (
        groupByDay(items).map(([key, services]) => (
          <List key={key} header={dayLabel(services[0].starts_at)}>
            {services.map((s) => {
              const subtitle = s.status === "cancelado" ? "Cancelado" : s.checked_in ? "Presença registrada" : s.notes ?? undefined;
              const title = `${time(s.starts_at)} · ${s.name}`;
              return s.youtube_url && s.status !== "cancelado" ? (
                <ListLink key={s.id} href={s.youtube_url} external title={title} subtitle={subtitle ?? "Ao vivo no YouTube"} leading={<Icon name="play" />} />
              ) : (
                <ListRow key={s.id} title={<span className={s.status === "cancelado" ? "line-through text-text-secondary" : undefined}>{title}</span>} subtitle={subtitle} leading={<Icon name={s.checked_in ? "check" : "calendar"} />} />
              );
            })}
          </List>
        ))
      )}
    </main>
  );
}
