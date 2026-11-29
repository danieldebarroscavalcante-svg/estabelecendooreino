import type { Metadata } from "next";

import { LegalDocument } from "../legal-document";

export const metadata: Metadata = { title: "Política de privacidade" };

export default function PrivacidadePage() {
  return <LegalDocument kind="privacidade" />;
}
