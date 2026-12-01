/** Types of the MER HOME groups (same shapes as the API). */

export type PublicCell = { id: string; name: string; meeting: string; district: string | null; latitude: number | null; longitude: number | null };

export type CellSummary = {
  id: string;
  name: string;
  meeting: string;
  meeting_weekday: number;
  meeting_time: string;
  district: string | null;
  status: "ativa" | "multiplicando" | "pausada";
  accepts_visitors: boolean;
  supervision: { id: string; name: string } | null;
  network: { id: string; name: string } | null;
  leaders: string[];
  has_location: boolean;
  members?: number;
  pending_requests?: number;
};

export type CellMember = { id: string; name: string; role: string; role_label: string; phone: string | null; joined_on: string };

export type CellDetail = CellSummary & {
  description: string | null;
  address: { cep: string | null; street: string | null; number: string | null; complement: string | null; district: string | null; city: string | null };
  location: { latitude: number; longitude: number } | null;
  parent_cell: { id: string; name: string } | null;
  can_edit: boolean;
  can_manage: boolean;
  leader_ids: string[];
  members: CellMember[] | null;
};

export type CellMeta = {
  label: string;
  networks: { id: string; name: string; is_active: boolean }[];
  supervisions: { id: string; name: string; is_active: boolean; network_id: string | null }[];
  can_manage: boolean;
};

export type JoinRequest = { id: string; cell: { id: string; name: string }; name: string; phone: string | null; email: string | null; message: string | null; status: string; created_at: string };

export const STATUS_LABELS: Record<CellSummary["status"], string> = { ativa: "Ativo", multiplicando: "Multiplicando", pausada: "Pausado" };
