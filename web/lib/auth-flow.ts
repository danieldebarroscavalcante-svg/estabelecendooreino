import type { AuthStep } from "./api";

/** Where to go after a sign-in step, keeping the page the person wanted to open. */
export function nextUrl(step: AuthStep, next: string): string {
  const q = `next=${encodeURIComponent(next)}`;
  switch (step.next) {
    case "session":
      return next;
    case "mfa":
      return `/entrar/verificacao?${q}`;
    case "mfa_setup":
      return `/entrar/verificacao?modo=configurar&${q}`;
    case "register":
      return `/entrar/cadastro?${q}`;
  }
}
