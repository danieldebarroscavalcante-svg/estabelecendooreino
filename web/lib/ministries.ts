/** Types of the ministries (same shapes as the API). */

export type MinistryFunction = { id: string; name: string; is_active?: boolean };

export type MinistrySummary = {
  id: string;
  name: string;
  kind: "ministerio" | "departamento";
  description: string | null;
  is_active: boolean;
  parent: { id: string; name: string } | null;
  leaders: string[];
  functions: MinistryFunction[];
  members: number | null;
};

export type MinistryMember = { id: string; name: string; phone: string | null; joined_on: string; functions: MinistryFunction[] };

export type MinistryDetail = MinistrySummary & {
  can_edit: boolean;
  can_manage: boolean;
  leader_ids: string[];
  all_functions: (MinistryFunction & { is_active: boolean })[] | null;
  departments: { id: string; name: string }[];
  members: MinistryMember[] | null;
};
