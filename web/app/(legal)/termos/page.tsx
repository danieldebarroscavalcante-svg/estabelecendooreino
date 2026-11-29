import type { Metadata } from "next";

import { LegalDocument } from "../legal-document";

export const metadata: Metadata = { title: "Termo de uso" };

export default function TermosPage() {
  return <LegalDocument kind="termos" />;
}
