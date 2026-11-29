import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Icon, type IconName } from "./icon";

type Tone = "info" | "success" | "warning" | "error";

const tones: Record<Tone, { icon: IconName; color: string }> = {
  info: { icon: "info", color: "text-text-secondary" },
  success: { icon: "check", color: "text-success" },
  warning: { icon: "warning", color: "text-warning" },
  error: { icon: "warning", color: "text-danger" },
};

export function Notice({ tone = "info", title, children, className }: { tone?: Tone; title?: string; children?: ReactNode; className?: string }) {
  const { icon, color } = tones[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cn("flex gap-3 rounded-control bg-fill px-4 py-3", className)}>
      <Icon name={icon} className={cn("shrink-0 mt-0.5", color)} />
      <div className="min-w-0">
        {title && <p className={cn("headline", tone !== "info" && color)}>{title}</p>}
        {children && <div className="footnote text-text-secondary mt-0.5">{children}</div>}
      </div>
    </div>
  );
}
