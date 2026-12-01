import { PANEL_SECTIONS } from "./roles";

/** Client for the FastAPI backend. Same origin: cookies carry the session, no tokens in JavaScript. */

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

let refreshing: Promise<boolean> | null = null;

function refreshOnce(): Promise<boolean> {
  refreshing ??= fetch("/api/v1/auth/refresh", { method: "POST", credentials: "same-origin" })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => {
      setTimeout(() => (refreshing = null), 0);
    });
  return refreshing;
}

type Options = { method?: string; body?: unknown; retry?: boolean; headers?: Record<string, string> };

export async function api<T>(path: string, { method = "GET", body, retry = true, headers }: Options = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    credentials: "same-origin",
    headers: { ...(body === undefined ? {} : { "Content-Type": "application/json" }), ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 401 && retry && !headers && !path.startsWith("/auth/")) {
    if (await refreshOnce()) return api<T>(path, { method, body, retry: false });
  }
  if (!response.ok) {
    let code = "error";
    let message = "Algo deu errado. Tente de novo em instantes.";
    try {
      const data = await response.json();
      const detail = data?.detail;
      if (detail?.code) {
        code = detail.code;
        message = detail.message;
      } else if (Array.isArray(detail)) {
        code = "validation";
        message = "Confira os dados preenchidos.";
      }
    } catch {
      /* not JSON */
    }
    throw new ApiError(response.status, code, message);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export type AuthStep = { next: "session" | "mfa" | "mfa_setup" | "register"; email?: string | null; name?: string | null };

export type Me = {
  account_id: string;
  email: string;
  name: string;
  status: string;
  roles: string[];
  roles_waiting_mfa: string[];
  permissions: Record<string, string[]>;
  mfa_enabled: boolean;
  mfa_verified: boolean;
  recovery_codes_left: number;
  legal_pending: number[];
  consents_missing: string[];
};

export function can(me: Me, permission: string): boolean {
  return permission in me.permissions;
}

/** Has the permission for the whole church, not only for a cell, ministry or event. */
export function canChurch(me: Me, permission: string): boolean {
  return (me.permissions[permission] ?? []).some((reach) => reach === "church" || reach.startsWith("church:"));
}

/** Has the permission beyond their own records (a group, a ministry or the church). */
export function canBeyondOwn(me: Me, permission: string): boolean {
  return (me.permissions[permission] ?? []).some((reach) => reach !== "own");
}

export function panelSections(me: Me) {
  return PANEL_SECTIONS.filter((s) => (s.churchWide ? canChurch(me, s.permission) : "notOwn" in s ? canBeyondOwn(me, s.permission) : can(me, s.permission)) || ("alsoChurch" in s && canChurch(me, s.alsoChurch)) || ("alsoAny" in s && can(me, s.alsoAny)));
}

/** Only relative paths inside the site, never another origin. */
export function safeNext(next: string | null | undefined, fallback = "/app"): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : fallback;
}
