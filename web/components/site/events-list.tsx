"use client";

import Link from "next/link";

import { useSite } from "@/components/site/use-site";
import { Icon } from "@/components/ui/icon";
import { Spinner } from "@/components/ui/spinner";
import { eventWhen } from "@/lib/site";

export function EventsList({ limit }: { limit?: number }) {
  const site = useSite();
  if (!site)
    return (
      <div className="grid place-items-center py-10 text-text-secondary" role="status" aria-label="Carregando">
        <Spinner />
      </div>
    );
  const items = limit ? site.events.slice(0, limit) : site.events;
  if (items.length === 0) return <p className="text-text-secondary">Não há eventos abertos agora. Volte em breve.</p>;
  return (
    <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
      {items.map((e) => (
        <li key={e.slug}>
          <Link href={`/e/${e.slug}`} className="flex min-h-[64px] items-center justify-between gap-3 px-5 py-4">
            <span className="min-w-0">
              <span className="block font-medium">{e.title}</span>
              <span className="block footnote text-text-secondary">
                {eventWhen(e.starts_at)}
                {e.venue && ` · ${e.venue}`}
              </span>
            </span>
            <Icon name="chevron" size={16} className="shrink-0 text-text-secondary" />
          </Link>
        </li>
      ))}
    </ul>
  );
}
