/** Types of the journey, consolidation tasks and absence alerts (same shapes as the API). */

export type CarePerson = { id: string; name: string; phone: string | null; email: string | null };

export type Task = {
  id: string;
  person: CarePerson;
  assignee: string | null;
  level: 0 | 1 | 2;
  level_label: string;
  due_at: string;
  overdue: boolean;
  attempts: number;
  last_attempt_at: string | null;
  created_at: string;
  done_at: string | null;
  outcome: string | null;
  outcome_label: string | null;
};

export type Alert = {
  id: string;
  person: CarePerson;
  cell: string | null;
  weeks_absent: number;
  last_presence_at: string | null;
  status: "aberto" | "contatado" | "voltou";
  outcome: string | null;
  created_at: string;
};

export type Step = { id: string; position: number; name: string; sla_hours: number | null; completion: string; completion_label: string; is_active: boolean };
export type Track = { id: string; name: string; description: string | null; is_default: boolean; is_active: boolean; steps: Step[] };

export type Board = {
  track: { id: string; name: string } | null;
  columns: { step: { id: string; name: string; completion_label: string; sla_hours: number | null }; people: { enrollment_id: string; person: { id: string; name: string }; since: string; late: boolean }[] }[];
};

export type PersonJourney = {
  can_edit: boolean;
  enrollments: { id: string; track: string; status: string; started_at: string; steps: { id: string; name: string; completion_label: string; done_at: string | null; automatic: boolean }[] }[];
  available_tracks: { id: string; name: string }[];
};

export const TASK_OUTCOMES = [
  { value: "contato_feito", label: "Falei com a pessoa" },
  { value: "nao_atendeu", label: "Não atendeu" },
  { value: "numero_errado", label: "Número errado" },
  { value: "nao_quer_contato", label: "Não quer contato" },
];

export const ALERT_OUTCOMES = [
  { value: "contato_feito", label: "Falei com a pessoa" },
  { value: "nao_atendeu", label: "Não atendeu" },
  { value: "voltou", label: "Já voltou" },
];

export function whatsapp(phone: string | null): string | null {
  return phone ? `https://wa.me/55${phone}` : null;
}

export function slaLabel(hours: number | null): string {
  if (hours === null) return "sem prazo";
  if (hours < 72) return `${hours} h`;
  return `${Math.round(hours / 24)} dias`;
}
