import type { Metadata } from "next";
import Link from "next/link";

import { LinkButton } from "@/components/ui/button";

export const metadata: Metadata = { title: "Cadastro da família · MER" };

const STEPS = [
  { title: "Entre com seu e-mail", text: "Você recebe um código de 6 dígitos. Não precisa de senha." },
  { title: "Complete seus dados", text: "Celular, nascimento e endereço. O CEP preenche a rua para você." },
  { title: "Cadastre sua família", text: "Cônjuge e filhos, para eventos e para o MER KIDS." },
];

export default function CadastroPage() {
  return (
    <>
      <h1 className="title-1 text-center">Cadastro da família</h1>
      <p className="text-text-secondary text-center mt-2">Leva menos de 3 minutos. A secretaria confere e você passa a usar o app da igreja.</p>
      <ol className="mt-8 space-y-3">
        {STEPS.map((step, i) => (
          <li key={step.title} className="flex gap-4 rounded-card bg-surface p-4 shadow-card">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-accent text-on-accent headline" aria-hidden="true">
              {i + 1}
            </span>
            <div>
              <p className="headline">{step.title}</p>
              <p className="footnote text-text-secondary mt-0.5">{step.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <LinkButton href="/entrar?next=/app/eu/completar" size="large" block className="mt-8">
        Começar
      </LinkButton>
      <p className="footnote text-text-secondary text-center mt-6">
        Primeira vez na igreja e só quer deixar seu contato?{" "}
        <Link href="/visitante" className="text-accent-text underline-offset-4 hover:underline">
          Sou visitante
        </Link>
      </p>
    </>
  );
}
