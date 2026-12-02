"use client";

import { FamilyManager } from "@/components/people/family-manager";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";

export default function FamiliaPage() {
  return (
    <>
      <NavBar title="Família" back={{ href: "/app/eu", label: "Eu" }} />
      <main className="mx-auto max-w-xl px-4 pb-10">
        <LargeTitle subtitle="Cadastre seus filhos e outros menores sob sua responsabilidade para inscrevê-los em eventos e no MER KIDS.">Minha família</LargeTitle>
        <FamilyManager />
      </main>
    </>
  );
}
