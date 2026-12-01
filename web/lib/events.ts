/** Types of events (same shapes as the API) and their labels. */

import { dayLabel, time } from "@/lib/services";

export type EventStatus = "draft" | "published" | "open" | "closed" | "finished";

export const STATUS_LABEL: Record<EventStatus, string> = {
  draft: "Rascunho",
  published: "Página no ar",
  open: "Inscrições abertas",
  closed: "Inscrições encerradas",
  finished: "Encerrado",
};

export const AGE_LABEL: Record<string, string> = { adulto: "Adulto", crianca: "Criança", idoso: "Idoso" };

export const TICKET_STATUS: Record<string, string> = { valid: "Inscrito", used: "Presente", cancelled: "Cancelado" };

export type PublicEvent = {
  slug: string;
  title: string;
  subtitle: string | null;
  description: string | null;
  venue_name: string | null;
  venue_address: string | null;
  status: EventStatus;
  starts_at: string;
  doors_open_at: string | null;
  max_tickets_per_order: number;
  available: number;
  priority_available: number;
  waitlist_waiting: number;
  invite: { name: string; quantity: number; hold_until: string } | null;
};

export type PublicTicket = {
  id: string;
  attendee_name: string;
  age_group: string;
  type_name: string;
  priority: boolean;
  accessibility_need: string | null;
  status: "valid" | "used" | "cancelled";
  qr: string | null;
  qr_image: string | null;
};

export type PublicOrder = {
  code: string;
  token: string;
  status: "confirmed" | "cancelled";
  buyer_name: string;
  buyer_email: string;
  created_at: string;
  email_sent: boolean;
  event: PublicEvent;
  tickets: PublicTicket[];
};

export type EventSummary = {
  slug: string;
  title: string;
  status: EventStatus;
  starts_at: string;
  capacity: number;
  registration_limit: number;
  registered: number;
  ministry: string | null;
  level: "admin" | "producao" | "recepcao" | "numeros";
  level_label: string;
};

export type Quota = { quantity: number; issued: number };

export type EventSettings = EventSummary & {
  subtitle: string | null;
  venue_name: string | null;
  venue_address: string | null;
  description: string | null;
  doors_open_at: string | null;
  overbooking_percent: number;
  max_tickets_per_order: number;
  priority_quota: number;
  reserved_quotas: { id: string; name: string; quantity: number; issued: number }[];
  general: Quota;
  priority: Quota;
  can_edit: boolean;
  can_view_people: boolean;
};

export type Registration = {
  code: string;
  buyer_name: string;
  buyer_email: string;
  buyer_phone: string | null;
  status: "confirmed" | "cancelled";
  is_test: boolean;
  source: string | null;
  created_at: string;
  email_sent: boolean;
  tickets: { id: string; attendee_name: string; age_group: string; type_name: string; priority: boolean; accessibility_need: string | null; status: string; checked_in_at: string | null }[];
};

export type WaitlistRow = {
  id: string;
  position: number | null;
  name: string;
  email: string;
  phone: string | null;
  quantity: number;
  status: "waiting" | "notified" | "registered" | "expired" | "left";
  created_at: string;
  hold_until: string | null;
};

export const WAITLIST_STATUS: Record<WaitlistRow["status"], string> = {
  waiting: "Na fila",
  notified: "Avisado",
  registered: "Inscrito",
  expired: "Não usou a vaga",
  left: "Saiu da fila",
};

export type ReceptionAttendee = {
  id: string;
  name: string;
  age_group: string;
  type_name: string;
  priority: boolean;
  accessibility_need: string | null;
  status: "valid" | "used" | "cancelled";
  checked_in_at: string | null;
  checked_in_by: string | null;
};

export type ReceptionOrder = { code: string; buyer_name: string; tickets: ReceptionAttendee[] };

export type ReceptionSummary = { capacity: number; registration_limit: number; registered: number; present: number; priority_present: number };

export type ScanResult = {
  result: "ok" | "already" | "cancelled" | "invalid" | "other_event";
  message: string;
  summary: ReceptionSummary;
  ticket: ReceptionAttendee | null;
  order: ReceptionOrder | null;
};

export function eventWhen(iso: string): string {
  return `${dayLabel(iso)} · ${time(iso)}`;
}

const TZ = "America/Sao_Paulo";

/** "2026-11-19T18:30" in São Paulo time, for datetime-local inputs. */
export function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const parts = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(
    new Date(iso),
  );
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}T${get("hour")}:${get("minute")}`;
}

/** A datetime-local value is São Paulo time; the API reads a naive value as the church's time zone. */
export function fromLocalInput(value: string): string | null {
  return value ? `${value}:00` : null;
}
