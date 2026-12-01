/** Types and formats for services, attendance and the membership card (same shapes as the API). */

export type ServiceItem = {
  id: string;
  name: string;
  starts_at: string;
  ends_at: string;
  status: "agendado" | "cancelado";
  takes_attendance: boolean;
  checkin_opens_at: string;
  youtube_url: string | null;
  notes: string | null;
  checked_in: boolean | null;
  attendance_count: number | null;
  headcount: { adults: number; children: number } | null;
};

export type Template = {
  id: string;
  name: string;
  weekday: number;
  weekday_label: string;
  start_time: string;
  duration_min: number;
  takes_attendance: boolean;
  checkin_opens_min: number;
  is_active: boolean;
};

export type CheckinStatus = { services: ServiceItem[]; location_consent: boolean; temple_ready: boolean };

export const WEEKDAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];

const TZ = "America/Sao_Paulo";

export function time(iso: string): string {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: TZ }).replace(":00", "h").replace(":", "h");
}

export function dayLabel(iso: string, today = new Date()): string {
  const fmt = (d: Date) => d.toLocaleDateString("en-CA", { timeZone: TZ });
  const day = fmt(new Date(iso));
  if (day === fmt(today)) return "Hoje";
  if (day === fmt(new Date(today.getTime() + 86_400_000))) return "Amanhã";
  const text = new Date(iso).toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long", timeZone: TZ });
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function groupByDay(items: ServiceItem[]): [string, ServiceItem[]][] {
  const groups = new Map<string, ServiceItem[]>();
  for (const item of items) {
    const key = new Date(item.starts_at).toLocaleDateString("en-CA", { timeZone: TZ });
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  return [...groups.entries()];
}

/** Current position of the phone. It goes to the API only to compare with the temple and is never kept. */
export function currentPosition(): Promise<{ latitude: number; longitude: number; accuracy: number }> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject(new Error("unsupported"));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ latitude: p.coords.latitude, longitude: p.coords.longitude, accuracy: p.coords.accuracy }),
      (e) => reject(e),
      { enableHighAccuracy: true, timeout: 15_000, maximumAge: 30_000 },
    );
  });
}
