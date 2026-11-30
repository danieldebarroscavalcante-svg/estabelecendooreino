"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, type ReactNode } from "react";

import { Logo } from "@/components/brand/logo";
import { Icon } from "@/components/ui/icon";
import { panelSections } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useSession } from "@/lib/session";

export function PanelShell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh bg-bg-subtle md:grid md:grid-cols-[248px_1fr]">
      <aside className="glass sticky top-0 z-30 border-b border-separator/60 md:h-dvh md:border-b-0 md:border-r">
        <div className="flex items-center gap-3 px-4 h-14">
          <Logo size={28} />
          <span className="headline">Painel MER</span>
        </div>
        {/* The current path is runtime data: only the menu waits for it, never the page content. */}
        <Suspense fallback={<PanelNav pathname={null} />}>
          <CurrentNav />
        </Suspense>
      </aside>
      <main className="mx-auto w-full max-w-5xl px-4 py-6 md:px-8 md:py-10">{children}</main>
    </div>
  );
}

function CurrentNav() {
  return <PanelNav pathname={usePathname()} />;
}

function PanelNav({ pathname }: { pathname: string | null }) {
  const { me } = useSession();
  const items = [{ href: "/painel", label: "Visão geral", icon: "grid" as const }, ...panelSections(me)];
  return (
    <nav aria-label="Seções do painel" className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col md:pb-0">
      {items.map((item) => {
        const active = pathname !== null && (item.href === "/painel" ? pathname === "/painel" : pathname.startsWith(item.href));
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn("flex min-h-[44px] shrink-0 items-center gap-3 rounded-control px-3 transition-colors", active ? "bg-fill font-semibold text-text" : "text-text-secondary hover:bg-fill")}
          >
            <Icon name={item.icon} size={20} className={active ? "text-accent-text" : undefined} />
            {item.label}
          </Link>
        );
      })}
      <Link href="/app" className="flex min-h-[44px] shrink-0 items-center gap-3 rounded-control px-3 text-text-secondary hover:bg-fill md:mt-6">
        <Icon name="back" size={20} />
        Voltar ao app
      </Link>
    </nav>
  );
}
