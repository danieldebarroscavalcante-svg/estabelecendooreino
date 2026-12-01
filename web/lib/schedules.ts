/** Types of the schedules (same shapes as the API) and their labels. */

import { dayLabel, time } from "@/lib/services";

export type ScheduleService = {
  id: string;
  name: string;
  starts_at: string;
  ends_at: string;
  status: string;
};

export type ScheduleSummary = {
  id: string;
  status: "rascunho" | "publicada";
  needed: number;
  filled: number;
  confirmed: number;
  declined: number;
};

export type AssignmentStatus =
  | "pendente"
  | "confirmado"
  | "recusado"
  | "trocado";

export type SwapInfo = {
  id: string;
  status: "aguardando_colega" | "aguardando_lider";
  colleague: { id: string; name: string };
} | null;

export type ScheduleDetail = ScheduleSummary & {
  ministry: { id: string; name: string };
  service: ScheduleService;
  published_at: string | null;
  can_edit: boolean;
  slots: {
    function: { id: string; name: string };
    needed: number;
    assignments: {
      id: string;
      person: { id: string; name: string };
      status: AssignmentStatus;
      decline_reason: string | null;
      swap: SwapInfo;
    }[];
  }[];
};

export type Board = {
  ministries: { id: string; name: string }[];
  ministry: { id: string; name: string } | null;
  can_edit: boolean;
  services: (ScheduleService & { schedule: ScheduleSummary | null })[];
};

export type MySchedules = {
  items: {
    id: string;
    ministry: string;
    function: string;
    service: ScheduleService;
    status: AssignmentStatus;
    decline_reason: string | null;
    swap: SwapInfo;
    team: { name: string; function: string; status: AssignmentStatus }[];
  }[];
  swap_requests: { id: string; from: string; label: string }[];
  blocks: {
    id: string;
    starts_on: string;
    ends_on: string;
    note: string | null;
  }[];
};

export const STATUS_LABEL: Record<AssignmentStatus, string> = {
  pendente: "Aguardando resposta",
  confirmado: "Confirmado",
  recusado: "Recusou",
  trocado: "Trocou",
};

export const SWAP_LABEL = {
  aguardando_colega: "Troca pedida: aguardando o colega",
  aguardando_lider: "Troca aceita: aguardando a liderança",
} as const;

export function serviceWhen(service: { starts_at: string }): string {
  return `${dayLabel(service.starts_at)} · ${time(service.starts_at)}`;
}

export function shortDate(isoDate: string): string {
  return new Date(isoDate + "T12:00:00").toLocaleDateString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
  });
}
