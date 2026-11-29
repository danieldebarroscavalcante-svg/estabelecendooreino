"use client";

import { SessionGate } from "@/lib/session";

import { PanelShell } from "./panel-shell";

export default function PanelLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionGate>
      <PanelShell>{children}</PanelShell>
    </SessionGate>
  );
}
