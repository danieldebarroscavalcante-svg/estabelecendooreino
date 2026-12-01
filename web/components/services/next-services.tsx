"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { dayLabel, groupByDay, time, type ServiceItem } from "@/lib/services";

/** The next day with services, for the home screen. */
export function NextServices() {
  const [items, setItems] = useState<ServiceItem[] | null>(null);

  useEffect(() => {
    api<ServiceItem[]>("/services?days=10")
      .then(setItems)
      .catch(() => setItems([]));
  }, []);

  const next = items ? groupByDay(items.filter((s) => new Date(s.ends_at) > new Date()))[0] : undefined;
  if (!next) return null;
  const [, services] = next;
  return (
    <Card className="mt-4 reveal">
      <p className="caption uppercase tracking-wider text-accent-text font-semibold">{dayLabel(services[0].starts_at)}</p>
      <ul className="mt-3 space-y-3">
        {services.map((s) => (
          <li key={s.id} className="flex items-baseline gap-4">
            <span className="title-2 w-14 tabular-nums">{time(s.starts_at)}</span>
            <span className={s.status === "cancelado" ? "line-through text-text-secondary" : undefined}>{s.name}</span>
            {s.status === "cancelado" && <span className="footnote text-danger">cancelado</span>}
          </li>
        ))}
      </ul>
      <div className="mt-4 flex items-center justify-between gap-3">
        <p className="footnote text-text-secondary">Rua Clarinia, 35 · Guaianases · São Paulo</p>
        <Link href="/app/agenda" className="footnote text-accent-text shrink-0">
          Ver agenda
        </Link>
      </div>
    </Card>
  );
}
