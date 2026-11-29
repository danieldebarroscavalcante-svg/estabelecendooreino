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

/** Panel sections available in milestone M1 and the permission that opens each one. */
export const PANEL_SECTIONS = [
  { href: "/painel/papeis", label: "Papéis e acesso", permission: "access_admin.read", icon: "key" },
  { href: "/painel/privacidade", label: "Pedidos LGPD", permission: "privacy_requests.read", icon: "shield" },
  { href: "/painel/auditoria", label: "Auditoria", permission: "audit.read", icon: "list" },
] as const;
