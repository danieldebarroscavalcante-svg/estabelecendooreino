import Link from "next/link";
import type { ReactNode } from "react";

import { Icon } from "./icon";

/** Sticky translucent bar with blur, and a large title below it, as in iOS. */
export function NavBar({ title, back, trailing }: { title: string; back?: { href: string; label: string }; trailing?: ReactNode }) {
  return (
    <header className="sticky top-0 z-30 glass border-b border-separator/60">
      <div className="mx-auto flex h-12 max-w-3xl items-center justify-between gap-2 px-4">
        <div className="min-w-[88px]">
          {back && (
            <Link href={back.href} className="inline-flex items-center gap-0.5 -ml-2 min-h-[44px] px-1 text-accent-text">
              <Icon name="back" size={22} />
              <span className="truncate">{back.label}</span>
            </Link>
          )}
        </div>
        <p className="headline truncate">{title}</p>
        <div className="min-w-[88px] flex justify-end">{trailing}</div>
      </div>
    </header>
  );
}

export function LargeTitle({ children, subtitle }: { children: ReactNode; subtitle?: ReactNode }) {
  return (
    <div className="pt-4 pb-2">
      <h1 className="title-large">{children}</h1>
      {subtitle && <p className="text-text-secondary mt-1">{subtitle}</p>}
    </div>
  );
}
