/** Types of the health dashboard (same shapes as the API). */

export type Trend = { previous: number | null; delta: number | null };

export type Step = { id: string; name: string; enrolled: number; done: number; rate: number | null };

export type Health = {
  aggregate_only: boolean;
  generated_at: string;
  members: { active: number } & Record<string, { value: number } & Trend | number>;
  attendance: Record<string, { services: number; average: number | null } & Trend>;
  retention: Record<string, { visitors: number; returned: number; rate: number | null } & Trend>;
  cells: { ativa: number; multiplicando: number; pausada: number; total: number };
  journey?: { track: string } & Record<string, Step[] | string>;
};

export type PersonRow = { id: string; name: string; status: string };
export type CellRow = { id: string; name: string; meeting: string };

/** "+2,5" / "-1" / "igual" for a change between two periods. */
export function deltaText(delta: number | null, unit = ""): string {
  if (delta === null) return "sem comparação";
  if (delta === 0) return "igual ao período anterior";
  return `${delta > 0 ? "+" : "−"}${Math.abs(delta).toLocaleString("pt-BR")}${unit} que no período anterior`;
}
