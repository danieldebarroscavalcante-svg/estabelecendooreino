/** Types of contributions (same shapes as the API) and money formatting. */

export type Fund = { id: string; name: string; description: string | null; is_active: boolean };

export type Donation = {
  id: string;
  fund: string;
  amount: string;
  status: "aguardando" | "confirmada" | "cancelada" | "nao_encontrada";
  status_label: string;
  source: "app" | "manual";
  method: string;
  txid: string | null;
  created_at: string;
  paid_on: string | null;
  receipt_number: string | null;
  note: string | null;
  pix?: { copy_paste: string; qr_image: string };
  person?: { id?: string; name: string; cpf: string | null } | null;
};

export type Offering = {
  id: string;
  received_on: string;
  service: { id: string; name: string; starts_at: string } | null;
  fund: string;
  method: string;
  amount: string;
  counted_by: string | null;
  note: string | null;
};

export function brl(value: string | number): string {
  return Number(value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

export function dateBR(isoDate: string): string {
  return new Date(isoDate.length === 10 ? isoDate + "T12:00:00" : isoDate).toLocaleDateString("pt-BR");
}

export function formatCpf(cpf: string | null | undefined): string {
  if (!cpf || cpf.length !== 11) return "";
  return `${cpf.slice(0, 3)}.${cpf.slice(3, 6)}.${cpf.slice(6, 9)}-${cpf.slice(9)}`;
}

/** "150", "150,5" or "1.500,00" typed by people into the API's "150.50". */
export function parseMoney(text: string): string {
  const clean = text.replace(/[^\d,.]/g, "");
  const normalized = clean.includes(",") ? clean.replace(/\./g, "").replace(",", ".") : clean;
  const value = Number(normalized);
  return Number.isFinite(value) ? value.toFixed(2) : "";
}
