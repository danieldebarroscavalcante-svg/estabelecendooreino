/** Role names as shown to people (same as the backend catalog). */
export const ROLE_NAMES: Record<string, string> = {
  visitor: "Visitante",
  member: "Membro",
  volunteer: "Voluntário",
  cell_leader: "Líder de MER HOME",
  supervisor: "Supervisor de MER HOME",
  ministry_leader: "Líder de ministério",
  secretary: "Secretaria",
  treasurer: "Tesouraria",
  fiscal_council: "Conselho fiscal",
  pastor: "Pastor",
  senior_pastor: "Pastor presidente",
  tech_admin: "Administrador técnico",
};

/** Panel sections and the permission that opens each one. `churchWide` sections need the permission for the whole church. */
export const PANEL_SECTIONS = [
  { href: "/painel/pessoas", label: "Pessoas", permission: "people.read", icon: "people", churchWide: true },
  { href: "/painel/recepcao", label: "Recepção", permission: "attendance.write", icon: "check", churchWide: true },
  { href: "/painel/cultos", label: "Cultos", permission: "attendance.read", icon: "calendar", churchWide: true },
  // Leaders and supervisors (write in their groups) and the secretariat (reads every group).
  { href: "/painel/cuidado", label: "Cuidado", permission: "journey.read", icon: "heart", churchWide: false, alsoAny: "absence_alerts.read" },
  // Ministry leaders, secretariat and pastors (write); members only see their own in the app.
  { href: "/painel/ministerios", label: "Ministérios", permission: "ministries.write", icon: "people", churchWide: false, alsoChurch: "ministries.read" },
  // Ministry leaders build the schedules; the secretariat and pastors follow them. A volunteer's own grant only opens "Minhas escalas" in the app.
  { href: "/painel/escalas", label: "Escalas", permission: "schedules.write", icon: "calendar", churchWide: false, notOwn: true, alsoChurch: "schedules.read" },
  // Secretariat and pastors, ministry leaders (their ministry's events) and the event team; treasury sees totals.
  { href: "/painel/eventos", label: "Eventos", permission: "event_management.write", icon: "ticket", churchWide: false, alsoAny: "event_management.read" },
  // Treasury (confirms and records), senior pastor (names), fiscal council and pastors (totals only, note 10).
  { href: "/painel/tesouraria", label: "Tesouraria", permission: "all_giving.read", icon: "heart", churchWide: true },
  // Leaders send to their groups; the secretariat and pastors to any segment (matrix "Comunicação segmentada").
  { href: "/painel/avisos", label: "Avisos", permission: "communication.write", icon: "info", churchWide: false },
  // Secretariat and pastors publish what shows in the app: messages, devotionals and reading plans.
  { href: "/painel/conteudo", label: "Conteúdo", permission: "content.write", icon: "play", churchWide: true },
  { href: "/painel/mer-home", label: "MER HOME", permission: "cells.write", icon: "home", churchWide: false, alsoChurch: "people.read" },
  { href: "/painel/papeis", label: "Papéis e acesso", permission: "access_admin.read", icon: "key", churchWide: false },
  { href: "/painel/privacidade", label: "Pedidos LGPD", permission: "privacy_requests.read", icon: "shield", churchWide: false },
  { href: "/painel/auditoria", label: "Auditoria", permission: "audit.read", icon: "list", churchWide: false },
] as const;
