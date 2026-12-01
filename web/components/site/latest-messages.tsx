"use client";

import { MessageRows } from "@/components/site/messages-list";
import { useSite } from "@/components/site/use-site";
import { Spinner } from "@/components/ui/spinner";

export function LatestMessages() {
  const site = useSite();
  if (!site)
    return (
      <div className="grid place-items-center py-10 text-text-secondary" role="status" aria-label="Carregando">
        <Spinner />
      </div>
    );
  if (site.messages.length === 0) return <p className="text-center text-text-secondary">As mensagens aparecem aqui assim que forem publicadas.</p>;
  return <MessageRows items={site.messages.slice(0, 3)} />;
}
