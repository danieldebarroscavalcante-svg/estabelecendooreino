import type { Metadata } from "next";
import { Suspense } from "react";

import { LoginFlow } from "./login-flow";

export const metadata: Metadata = { title: "Entrar" };

export default function EntrarPage() {
  return (
    <Suspense>
      <LoginFlow />
    </Suspense>
  );
}
