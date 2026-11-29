import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Icon } from "./icon";

/** Grouped list with rounded corners, like iOS Settings. */
export function List({ header, footer, children, className }: { header?: string; footer?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("my-6", className)}>
      {header && <h2 className="footnote uppercase tracking-[0.02em] text-text-secondary px-4 mb-1.5">{header}</h2>}
      <ul className="bg-surface rounded-card overflow-hidden shadow-card [&>li+li>*]:border-t [&>li+li>*]:border-separator/70">{children}</ul>
      {footer && <div className="footnote text-text-secondary px-4 mt-1.5">{footer}</div>}
    </section>
  );
}

const rowBase = "flex min-h-[52px] w-full items-center gap-3 px-4 py-2.5 text-left ml-0";

function RowContent({ title, subtitle, detail, leading, trailing }: { title: ReactNode; subtitle?: ReactNode; detail?: ReactNode; leading?: ReactNode; trailing?: ReactNode }) {
  return (
    <>
      {leading && <span className="shrink-0 text-accent-text">{leading}</span>}
      <span className="min-w-0 flex-1">
        <span className="block truncate">{title}</span>
        {subtitle && <span className="block footnote text-text-secondary">{subtitle}</span>}
      </span>
      {detail && <span className="shrink-0 text-text-secondary">{detail}</span>}
      {trailing}
    </>
  );
}

type RowProps = { title: ReactNode; subtitle?: ReactNode; detail?: ReactNode; leading?: ReactNode; trailing?: ReactNode };

export function ListRow(props: RowProps) {
  return (
    <li>
      <div className={rowBase}>
        <RowContent {...props} />
      </div>
    </li>
  );
}

export function ListLink({ href, external, ...props }: RowProps & { href: string; external?: boolean }) {
  const trailing = <Icon name={external ? "external" : "chevron"} size={18} className="shrink-0 text-text-secondary/70" />;
  return (
    <li>
      {external ? (
        <a href={href} className={cn(rowBase, "hover:bg-fill transition-colors")} target="_blank" rel="noreferrer">
          <RowContent {...props} trailing={trailing} />
        </a>
      ) : (
        <Link href={href} className={cn(rowBase, "hover:bg-fill transition-colors")}>
          <RowContent {...props} trailing={trailing} />
        </Link>
      )}
    </li>
  );
}

export function ListButton({ onClick, destructive, disabled, ...props }: RowProps & { onClick: () => void; destructive?: boolean; disabled?: boolean }) {
  return (
    <li>
      <button type="button" onClick={onClick} disabled={disabled} className={cn(rowBase, "hover:bg-fill transition-colors disabled:opacity-40", destructive ? "text-danger" : "text-accent-text")}>
        <RowContent {...props} />
      </button>
    </li>
  );
}
