import Link from "next/link";

import { Logo } from "@/components/brand/logo";

/** Pages that anyone opens from a QR code or a link in the groups, without signing in. */
export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-bg-subtle flex flex-col">
      <main className="flex-1 w-full max-w-md mx-auto px-4 pt-[max(2.5rem,env(safe-area-inset-top))] pb-10">
        <Link href="/" className="mx-auto mb-8 flex w-fit flex-col items-center gap-3 text-text" aria-label="Página inicial">
          <Logo size={56} />
          <span className="headline">Ministério Estabelecendo o Reino</span>
        </Link>
        {children}
      </main>
      <footer className="footnote text-text-secondary text-center pb-8 space-x-4">
        <Link href="/termos" className="hover:underline">
          Termo de uso
        </Link>
        <Link href="/privacidade" className="hover:underline">
          Privacidade
        </Link>
      </footer>
    </div>
  );
}
