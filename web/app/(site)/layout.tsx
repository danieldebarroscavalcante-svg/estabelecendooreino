import { SiteFooter, SiteHeader } from "@/components/site/site-chrome";

/** The church's public pages: anyone can open them without signing in. */
export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-5xl px-4 pb-16 pt-10">{children}</main>
      <SiteFooter />
    </>
  );
}
