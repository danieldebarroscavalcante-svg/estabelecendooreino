"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/cn";

import { Icon, type IconName } from "./icon";

export type Tab = { href: string; label: string; icon: IconName };

/** Bottom tab bar of the member app. On wide screens it stays at the bottom, centered. */
export function TabBar({ tabs, root }: { tabs: Tab[]; root: string }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Seções do app" className="fixed inset-x-0 bottom-0 z-40 glass border-t border-separator/60 pb-[env(safe-area-inset-bottom)]">
      <ul className="mx-auto grid max-w-xl grid-cols-5">
        {tabs.map((tab) => {
          const active = tab.href === root ? pathname === root : pathname.startsWith(tab.href);
          return (
            <li key={tab.href}>
              <Link
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className={cn("flex min-h-[52px] flex-col items-center justify-center gap-0.5 pt-1.5 caption font-medium transition-colors", active ? "text-accent-text" : "text-text-secondary")}
              >
                <Icon name={tab.icon} size={25} strokeWidth={active ? 2.2 : 1.8} />
                {tab.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
