/** Types of the content area (same shapes as the API). */

export type Reference = {
  text: string;
  links: { nvi: string; any: string };
  inline?: boolean;
};
export type BibleAvailable = {
  available: true;
  html: string[];
  attribution: string;
  biblica_url: string;
  stylesheet: string;
  version: string;
};
export type BibleText = { available: false; reason: string } | BibleAvailable;

export type Live = {
  channel_url: string | null;
  live_url: string | null;
  live_now: boolean;
  service: string | null;
};

export type Devotional = {
  id: string;
  publish_on: string;
  title: string;
  reference: string | null;
  links: { nvi: string; any: string } | null;
  inline?: boolean;
  body: string;
  author: string | null;
};

export type MessageSummary = {
  id: string;
  title: string;
  preacher: string | null;
  preached_on: string;
  youtube_url: string | null;
  audio_url: string | null;
  series: { id: string; title: string } | null;
  is_published: boolean;
  has_outline: boolean;
};

export type MessageFull = MessageSummary & {
  outline: string | null;
  references: Reference[];
  raw_references: string[];
  note: string | null;
};

export type PlanSummary = {
  id: string;
  title: string;
  description: string | null;
  is_active: boolean;
  total_days: number;
  enrolled: boolean;
  done: number;
  next_day: number | null;
  finished: boolean;
};

export type PlanDay = {
  day: number;
  references: Reference[];
  raw_references: string[];
  done: boolean;
};

export type Home = {
  live: Live;
  devotional: Devotional | null;
  streak: number;
  reading: { plan: PlanSummary; day: number; references: Reference[] }[];
};

export function dateLong(isoDate: string): string {
  return new Date(isoDate + "T12:00:00").toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

export function dateShort(isoDate: string): string {
  return new Date(isoDate + "T12:00:00").toLocaleDateString("pt-BR");
}

/** The privacy-friendly embed address of a YouTube link, or null when it is not one. */
export function youtubeEmbed(url: string): string | null {
  try {
    const u = new URL(url);
    const id =
      u.hostname === "youtu.be"
        ? u.pathname.slice(1)
        : u.hostname.endsWith("youtube.com")
          ? (u.searchParams.get("v") ??
            (u.pathname.startsWith("/live/") ? u.pathname.slice(6) : null))
          : null;
    return id && /^[\w-]{6,20}$/.test(id)
      ? `https://www.youtube-nocookie.com/embed/${id}`
      : null;
  } catch {
    return null;
  }
}
