/** Types and Brazilian formats for people and families (same shapes as the API). */

export type PersonDetail = {
  id: string;
  full_name: string;
  social_name: string | null;
  nickname: string | null;
  birth_date: string | null;
  gender: string | null;
  cpf: string | null;
  email: string | null;
  phone: string | null;
  cep: string | null;
  street: string | null;
  number: string | null;
  complement: string | null;
  district: string | null;
  city: string | null;
  state: string | null;
  marital_status: string | null;
  status: string;
  status_key: string;
  baptism_date: string | null;
  membership_date: string | null;
  custom_fields: Record<string, unknown>;
  has_account: boolean;
  is_minor: boolean;
  created_at: string;
};

export type PersonSummary = {
  id: string;
  name: string;
  full_name: string;
  status: string | null;
  status_key: string | null;
  email: string | null;
  phone: string | null;
  cpf: string | null;
  birth_date: string | null;
};

export type Status = { key: string; name: string; counts_as_member: boolean; allows_login: boolean; is_active: boolean; sort_order: number };

export type CustomField = { key: string; label: string; field_type: "text" | "number" | "date" | "boolean" | "select"; options: string[]; required: boolean; is_active: boolean; sort_order: number };

export type FamilyMember = { id: string; name: string; relation: string; relation_label: string; birth_date: string | null; is_minor: boolean; has_account: boolean; editable: boolean; is_you: boolean };

export type Family = { id: string; name: string; manages: boolean; members: FamilyMember[] };

export type TimelineEntry = { id: number; kind: string; title: string; occurred_at: string; sensitivity: string };

export const GENDERS = [
  { value: "feminino", label: "Feminino" },
  { value: "masculino", label: "Masculino" },
];

export const MARITAL = [
  { value: "solteiro", label: "Solteiro(a)" },
  { value: "casado", label: "Casado(a)" },
  { value: "uniao_estavel", label: "União estável" },
  { value: "divorciado", label: "Divorciado(a)" },
  { value: "viuvo", label: "Viúvo(a)" },
];

export const RELATIONS = [
  { value: "conjuge", label: "Cônjuge" },
  { value: "filho", label: "Filho ou filha" },
  { value: "responsavel", label: "Responsável" },
  { value: "outro", label: "Outro" },
];

export const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");

export const digits = (value: string | null | undefined) => (value ?? "").replace(/\D/g, "");

export function formatCpf(value: string | null | undefined): string {
  const d = digits(value).slice(0, 11);
  return d.replace(/^(\d{3})(\d)/, "$1.$2").replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d{1,2})$/, ".$1-$2");
}

export function formatPhone(value: string | null | undefined): string {
  const d = digits(value).slice(0, 11);
  if (d.length <= 2) return d;
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

export function formatCep(value: string | null | undefined): string {
  const d = digits(value).slice(0, 8);
  return d.length > 5 ? `${d.slice(0, 5)}-${d.slice(5)}` : d;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

export function age(iso: string | null | undefined, today = new Date()): number | null {
  if (!iso) return null;
  const [y, m, d] = iso.split("-").map(Number);
  let years = today.getFullYear() - y;
  if (today.getMonth() + 1 < m || (today.getMonth() + 1 === m && today.getDate() < d)) years -= 1;
  return years;
}

export function isValidCpf(value: string): boolean {
  const cpf = digits(value);
  if (cpf.length !== 11 || /^(\d)\1{10}$/.test(cpf)) return false;
  for (const size of [9, 10]) {
    let total = 0;
    for (let i = 0; i < size; i++) total += Number(cpf[i]) * (size + 1 - i);
    if (((total * 10) % 11) % 10 !== Number(cpf[size])) return false;
  }
  return true;
}
