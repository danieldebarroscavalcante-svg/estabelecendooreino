import type { SVGProps } from "react";

/* Ícones próprios, traço de 1.8 px em currentColor. Nenhum ícone proprietário da Apple. */
const PATHS = {
  home: "M3.5 10.5 12 3.5l8.5 7M5.5 9v11h4.75v-6h3.5v6h4.75V9",
  calendar: "M4 6.5h16v13.5H4zM4 10.5h16M8 3.5v4M16 3.5v4",
  play: "M3.5 5.5h17v13h-17zM10 9.25v5.5l4.75-2.75z",
  heart: "M12 19.5s-7.5-4.6-7.5-10A4.25 4.25 0 0 1 12 7a4.25 4.25 0 0 1 7.5 2.5c0 5.4-7.5 10-7.5 10z",
  people: "M9 11.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.6-3.4 3.3-5.5 6.5-5.5s5.9 2.1 6.5 5.5M16 4.75a3.25 3.25 0 0 1 0 6.5M18 14.75c1.9.6 3.2 2.4 3.5 5.25",
  plus: "M12 5v14M5 12h14",
  edit: "M4.5 19.5h4l10-10a2.83 2.83 0 0 0-4-4l-10 10zM13 7l4 4",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 13.5l1.6 1.25-2 3.5-1.9-.75a7.5 7.5 0 0 1-2.2 1.25L14.5 21h-4l-.4-2.25a7.5 7.5 0 0 1-2.2-1.25l-1.9.75-2-3.5 1.6-1.25a7.6 7.6 0 0 1 0-3L4 9.25l2-3.5 1.9.75a7.5 7.5 0 0 1 2.2-1.25L10.5 3h4l.4 2.25a7.5 7.5 0 0 1 2.2 1.25l1.9-.75 2 3.5-1.6 1.25a7.6 7.6 0 0 1 0 3z",
  person: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20.5c.8-3.8 3.9-6 7.5-6s6.7 2.2 7.5 6",
  chevron: "m9 5.5 6.5 6.5L9 18.5",
  back: "m15 5.5-6.5 6.5 6.5 6.5",
  search: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15.5 15.5l4.5 4.5",
  close: "M6 6l12 12M18 6 6 18",
  check: "m5 12.5 4.5 4.5L19 7.5",
  shield: "M12 3.5 5 6.25v5.5c0 4.25 3 7.5 7 8.75 4-1.25 7-4.5 7-8.75v-5.5z",
  download: "M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19.5h14",
  key: "M14.5 9.5a4 4 0 1 0-3.4 3.95L5 19.5V21h3v-2h2v-2h2l1.05-1.05",
  list: "M8.5 6.5h11M8.5 12h11M8.5 17.5h11M4.5 6.5h.01M4.5 12h.01M4.5 17.5h.01",
  lock: "M6 10.5h12v9.5H6zM8.5 10.5V7.75a3.5 3.5 0 0 1 7 0v2.75",
  grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5.5M12 7.5h.01",
  warning: "M12 4 2.75 19.5h18.5zM12 10v4.5M12 17.25h.01",
  external: "M14 4h6v6M20 4l-8.5 8.5M18 13.5V20H4V6h6.5",
  ticket: "M3.5 7h17v3.25a1.75 1.75 0 0 0 0 3.5V17h-17v-3.25a1.75 1.75 0 0 0 0-3.5zM14.5 7v10",
  logout: "M14.5 7.5V5H4.5v14h10v-2.5M10 12h10M17 8.5l3.5 3.5-3.5 3.5",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 22, ...props }: { name: IconName; size?: number } & SVGProps<SVGSVGElement>) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d={PATHS[name]} />
    </svg>
  );
}
