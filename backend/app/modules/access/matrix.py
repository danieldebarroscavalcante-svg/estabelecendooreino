"""Permission matrix, generated from docs/fase-0/04-matriz-de-permissoes.md.

Each cell keeps the notation of the document. tests/test_access_matrix.py checks that this
file and the document stay identical; change both together.
"""

ROLE_COLUMNS: tuple[str, ...] = (
    "visitor",
    "member",
    "volunteer",
    "cell_leader",
    "supervisor",
    "ministry_leader",
    "secretary",
    "treasurer",
    "fiscal_council",
    "pastor",
    "senior_pastor",
    "tech_admin",
)

MATRIX: dict[str, tuple[str, tuple[str, ...]]] = {
    "self_profile": (
        "Perfil e família próprios",
        ("E·p X·p ⤓·p", "E·p X·p ⤓·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p"),
    ),
    "people": (
        "Cadastro de pessoas",
        ("—", "—", "—", "V·c", "V·r", "V·m", "V E ⤓", "V¹", "—", "V E", "V E X ⤓", "—"),
    ),
    "journey": (
        "Jornada e consolidação",
        ("—", "—", "—", "V E·c", "V·r", "—", "V", "—", "—", "V E A", "V E A", "—"),
    ),
    "pastoral_care": (
        "Cuidado pastoral (visitas, notas)",
        ("—", "—", "—", "E·c²", "V·r²", "—", "—", "—", "—", "V E", "V E", "—"),
    ),
    "absence_alerts": (
        "Alerta de membro afastado",
        ("—", "—", "—", "V E·c", "V·r", "V·m", "—", "—", "—", "V E", "V E", "—"),
    ),
    "counseling": (
        "Aconselhamento",
        ("—", "E·p", "—", "—", "—", "—", "—", "—", "—", "V E", "V E", "—"),
    ),
    "prayer_wall": (
        "Oração: mural",
        ("V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E A", "V E A", "—"),
    ),
    "prayer_intercessors": (
        "Oração: só intercessores",
        ("—", "E·p", "—", "—", "—", "V·m³", "—", "—", "—", "V", "V", "—"),
    ),
    "prayer_pastors": (
        "Oração: só pastores",
        ("—", "E·p", "—", "—", "—", "—", "—", "—", "—", "V", "V", "—"),
    ),
    "cells": (
        "Células e participantes",
        ("V⁴", "V·p", "—", "V E·c", "V E·r", "—", "V", "—", "—", "V E", "V E A", "—"),
    ),
    "cell_reports": (
        "Relatório de célula",
        ("—", "—", "—", "E·c", "V·r", "—", "V", "V⁵", "—", "V", "V", "—"),
    ),
    "ministries": (
        "Ministérios e membros",
        ("—", "V·p", "V·p", "—", "—", "V E·m", "V E", "—", "—", "V E", "V E A", "—"),
    ),
    "schedules": (
        "Escalas",
        ("—", "—", "V E·p⁶", "—", "—", "V E A·m", "V", "—", "—", "V", "V", "—"),
    ),
    "attendance": (
        "Presença e check-in",
        ("—", "E·p", "E⁷", "V E·c", "V·r", "V·m", "V E", "—", "—", "V E", "V E ⤓", "—"),
    ),
    "kids": (
        "Kids",
        ("—", "E·p", "E⁸", "—", "—", "V E A·m", "V", "—", "—", "V", "V", "—"),
    ),
    "event_registration": (
        "Eventos: inscrição",
        ("E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "E·p"),
    ),
    "event_management": (
        "Eventos: gestão",
        ("—", "—", "E·t⁹", "—", "—", "V E·m", "V E ⤓", "V⁵", "V⁵", "V E", "V E A ⤓", "—"),
    ),
    "own_giving": (
        "Contribuições próprias",
        ("—", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p", "V E·p"),
    ),
    "all_giving": (
        "Contribuições de todos",
        ("—", "—", "—", "—", "—", "—", "—", "V E ⤓", "V¹⁰", "V¹⁰", "V ⤓", "—"),
    ),
    "finance_entries": (
        "Lançamentos, contas a pagar e receber",
        ("—", "—", "—", "—", "—", "E·m¹¹", "—", "V E", "V", "V¹⁰", "V A", "—"),
    ),
    "expense_approval": (
        "Aprovação de despesas",
        ("—", "—", "—", "—", "—", "—", "—", "—", "—", "—", "A", "—"),
    ),
    "budget": (
        "Orçamento",
        ("—", "—", "—", "—", "—", "V·m", "—", "V E", "V", "V", "V E A", "—"),
    ),
    "finance_reports": (
        "Relatórios financeiros e assembleia",
        ("—", "V¹²", "—", "—", "—", "V·m", "—", "V ⤓", "V ⤓", "V", "V ⤓", "—"),
    ),
    "campaigns": (
        "Campanhas",
        ("V", "V", "V", "V", "V", "V", "V", "V E", "V", "V E", "V E A", "—"),
    ),
    "assets": (
        "Patrimônio",
        ("—", "—", "—", "—", "—", "V·m", "V E", "V", "V", "V", "V E X", "—"),
    ),
    "reservations": (
        "Reservas de espaços",
        ("—", "—", "—", "E·c", "E·r", "E·m", "V E A", "—", "—", "E", "V E A", "—"),
    ),
    "secretariat": (
        "Secretaria, documentos e carteirinha",
        ("—", "V E·p¹³", "V·p", "V·p", "V·p", "V·p", "V E", "—", "—", "V", "V E A", "—"),
    ),
    "communication": (
        "Comunicação segmentada",
        ("—", "—", "—", "E·c", "E·r", "E·m", "E", "—", "—", "E", "E A", "—"),
    ),
    "content": (
        "Conteúdo e site",
        ("V", "V", "V", "V", "V", "V", "V E", "—", "—", "V E", "V E A", "—"),
    ),
    "courses": (
        "Cursos e EBD",
        ("—", "E·p", "E·t¹⁴", "—", "—", "V E·m", "V E", "—", "—", "V E", "V E", "—"),
    ),
    "health_dashboard": (
        "Painel de saúde",
        ("—", "—", "—", "V·c", "V·r", "V·m", "V", "V⁵", "V⁵", "V", "V", "—"),
    ),
    "access_admin": (
        "Papéis, usuários e configurações",
        ("—", "—", "—", "—", "—", "—", "—", "—", "—", "—", "V E A", "V E"),
    ),
    "audit": (
        "Auditoria",
        ("—", "—", "—", "—", "—", "—", "—", "—", "V¹⁵", "—", "V", "V¹⁶"),
    ),
    "privacy_requests": (
        "Pedidos LGPD do titular",
        ("E·p", "E·p", "E·p", "E·p", "E·p", "E·p", "V E", "—", "—", "—", "V A", "—"),
    ),
}
