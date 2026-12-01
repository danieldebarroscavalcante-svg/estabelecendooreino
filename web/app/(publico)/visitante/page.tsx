import type { Metadata } from "next";
import { Suspense } from "react";

import { VisitorForm } from "./visitor-form";

export const metadata: Metadata = { title: "Sou visitante · MER" };

export default function VisitantePage() {
  return (
    <>
      <h1 className="title-1 text-center">Que bom ter você aqui!</h1>
      <p className="text-text-secondary text-center mt-2">Deixe seu contato e alguém da igreja vai falar com você nesta semana.</p>
      <Suspense>
        <VisitorForm />
      </Suspense>
    </>
  );
}
