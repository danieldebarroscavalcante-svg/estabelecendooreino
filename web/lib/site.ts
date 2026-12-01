/** Types of the public site data (same shapes as the API). */

export type SiteService = { id: string; name: string; weekday: number; weekday_label: string; time: string };
export type SiteEvent = { slug: string; title: string; subtitle: string | null; venue: string | null; starts_at: string };
export type SiteMessage = { id: string; title: string; preacher: string | null; preached_on: string; series: string | null; youtube_url: string | null; audio_url: string | null };
export type SiteData = {
  name: string;
  address: string | null;
  services: SiteService[];
  events: SiteEvent[];
  messages: SiteMessage[];
  live: { channel_url: string | null; live_url: string | null; live_now: boolean; service: string | null };
};

/** "08:00" -> "8h", "09:30" -> "9h30". */
export function timeLabel(time: string): string {
  const [h, m] = time.split(":");
  return m === "00" ? `${Number(h)}h` : `${Number(h)}h${m}`;
}

export function eventWhen(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" });
}
