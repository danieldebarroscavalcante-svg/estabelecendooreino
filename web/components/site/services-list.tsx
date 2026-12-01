"use client";

import { useSite } from "@/components/site/use-site";
import { timeLabel } from "@/lib/site";

// Shown at once and replaced by the church's own schedule when it arrives.
const FALLBACK = [
  { id: "estudo", name: "Estudo Bíblico", weekday_label: "Domingo", time: "08:00" },
  { id: "cafe", name: "Café", weekday_label: "Domingo", time: "09:00" },
  { id: "culto", name: "Culto", weekday_label: "Domingo", time: "10:00" },
];

export function ServicesList() {
  const site = useSite();
  const items = site && site.services.length > 0 ? site.services : FALLBACK;
  return (
    <ul className="grid gap-4 md:grid-cols-3">
      {items.map((s) => (
        <li key={s.id} className="rounded-card bg-surface p-7 shadow-card">
          <p className="title-large text-accent-text tabular-nums">{timeLabel(s.time)}</p>
          <h2 className="title-2 mt-3">{s.name}</h2>
          <p className="text-text-secondary">{s.weekday_label}</p>
        </li>
      ))}
    </ul>
  );
}
