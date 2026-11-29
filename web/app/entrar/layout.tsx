import Link from "next/link";

import { Logo } from "@/components/brand/logo";

export default function EntrarLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-bg-subtle flex flex-col">
      <main className="flex-1 w-full max-w-md mx-auto px-4 pt-[max(3rem,env(safe-area-inset-top))] pb-10">
        <Link href="/" className="mx-auto mb-8 flex w-fit flex-col items-center gap-3 text-text" aria-label="Página inicial">
          <Logo size={64} />
          <span className="headline">Ministério Estabelecendo o Reino</span>
        </Link>
        {children}
      </main>
      <footer className="footnote text-text-secondary text-center pb-8 space-x-4">
        <Link href="/termos" className="hover:underline">Termo de uso</Link>
        <Link href="/privacidade" className="hover:underline">Privacidade</Link>
      </footer>
    </div>
  );
}
