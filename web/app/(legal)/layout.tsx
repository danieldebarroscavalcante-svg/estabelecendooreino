import Link from "next/link";

import { Logo } from "@/components/brand/logo";

export default function LegalLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="sticky top-0 z-30 glass border-b border-separator/60">
        <div className="mx-auto flex h-12 max-w-3xl items-center px-4">
          <Link href="/" className="flex items-center gap-2 headline">
            <Logo size={24} />
            MER
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-10">{children}</main>
    </>
  );
}
