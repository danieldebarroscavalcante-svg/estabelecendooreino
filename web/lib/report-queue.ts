/**
 * Reports waiting for a connection (F1-21). A MER HOME often meets where the signal is weak: when
 * sending fails for lack of network, the report stays on this phone and goes when the connection
 * returns. The report carries its own id, so sending it twice stores it once.
 */

import { api, ApiError } from "./api";

const KEY = "mer:report-queue";

export type QueuedReport = { cellId: string; cellName: string; body: Record<string, unknown> };

function read(): QueuedReport[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "[]") as QueuedReport[];
  } catch {
    return [];
  }
}

function write(items: QueuedReport[]) {
  try {
    if (items.length) localStorage.setItem(KEY, JSON.stringify(items));
    else localStorage.removeItem(KEY);
  } catch {
    /* private mode: nothing to keep */
  }
}

export function pendingReports(): QueuedReport[] {
  return read();
}

export function queueReport(item: QueuedReport) {
  write([...read().filter((q) => q.body.client_id !== item.body.client_id), item]);
}

/** Sends what is waiting. Reports refused by the server (not a network problem) leave the queue. */
export async function flushReports(): Promise<{ sent: number; failed: string[] }> {
  const items = read();
  const left: QueuedReport[] = [];
  const failed: string[] = [];
  let sent = 0;
  for (const item of items) {
    try {
      await api(`/cells/${item.cellId}/reports`, { method: "POST", body: item.body });
      sent += 1;
    } catch (e) {
      if (e instanceof ApiError && e.status !== 401) failed.push(`${item.cellName}: ${e.message}`);
      else left.push(item);
    }
  }
  write(left);
  return { sent, failed };
}

export function isOffline(error: unknown): boolean {
  return !(error instanceof ApiError);
}

export function cacheDraft(cellId: string, draft: unknown) {
  try {
    localStorage.setItem(`mer:report-draft:${cellId}`, JSON.stringify(draft));
  } catch {
    /* ignore */
  }
}

export function cachedDraft<T>(cellId: string): T | null {
  try {
    const raw = localStorage.getItem(`mer:report-draft:${cellId}`);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}
