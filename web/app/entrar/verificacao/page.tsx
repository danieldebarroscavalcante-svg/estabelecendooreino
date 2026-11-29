import type { Metadata } from "next";
import { Suspense } from "react";

import { TwoFactor } from "./two-factor";

export const metadata: Metadata = { title: "Verificação em duas etapas" };

export default function VerificacaoPage() {
  return (
    <Suspense>
      <TwoFactor />
    </Suspense>
  );
}
