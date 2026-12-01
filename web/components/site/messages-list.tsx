"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "@/components/ui/icon";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import { dateShort } from "@/lib/content";
import type { SiteMessage } from "@/lib/site";

export function MessageRows({ items }: { items: SiteMessage[] }) {
  return (
    <ul className="divide-y divide-separator/70 rounded-card bg-surface shadow-card">
      {items.map((m) => (
        <li key={m.id}>
          <Link href={`/mensagens/${m.id}`} className="flex min-h-[64px] items-center justify-between gap-3 px-5 py-4">
            <span className="min-w-0">
              <span className="block font-medium">{m.title}</span>
              <span className="block footnote text-text-secondary">
                {dateShort(m.preached_on)}
                {m.preacher && ` · ${m.preacher}`}
                {m.series && ` · ${m.series}`}
              </span>
            </span>
            <Icon name="chevron" size={16} className="shrink-0 text-text-secondary" />
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function MessagesList() {
  const [items, setItems] = useState<SiteMessage[] | null>(null);
  useEffect(() => {
    api<{ items: SiteMessage[] }>("/public/messages")
      .then((r) => setItems(r.items))
      .catch(() => setItems([]));
  }, []);
  if (!items)
    return (
      <div className="grid place-items-center py-10 text-text-secondary" role="status" aria-label="Carregando">
        <Spinner />
      </div>
    );
  if (items.length === 0) return <p className="text-text-secondary">As mensagens aparecem aqui assim que forem publicadas.</p>;
  return <MessageRows items={items} />;
}
