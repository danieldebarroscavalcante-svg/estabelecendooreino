"""Roles and grants derived from the permission matrix (docs/fase-0/04-matriz-de-permissoes.md).

Notation of a matrix cell, as in the document:
- letters: V read, E write, A approve, X delete or anonymize, ⤓ export; "—" means no access;
- suffix: ·p own (the person and their family), ·c/·r/·m/·t the scope of the role assignment
  (cell, network, ministry, event or class); no suffix means the whole church;
- a token without suffix inherits the suffix of the last token ("V E·m" = read and write in the ministry);
- superscript digits point to the notes of the document (partial access, such as aggregates only).
"""

from dataclasses import dataclass
from typing import Literal

from app.modules.access.matrix import MATRIX, ROLE_COLUMNS

Reach = Literal["own", "assignment", "church"]

ACTIONS = {"V": "read", "E": "write", "A": "approve", "X": "delete", "⤓": "export"}
SUFFIX_REACH: dict[str, Reach] = {"p": "own", "c": "assignment", "r": "assignment", "m": "assignment", "t": "assignment"}
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


@dataclass(frozen=True)
class Grant:
    permission: str
    reach: Reach
    notes: tuple[int, ...] = ()


@dataclass(frozen=True)
class RoleInfo:
    key: str
    name: str
    implicit: bool = False
    sensitive: bool = False
    requires_mfa: bool = False
    allowed_scopes: tuple[str, ...] = ("church",)


ROLES: dict[str, RoleInfo] = {
    r.key: r
    for r in [
        RoleInfo("visitor", "Visitante", implicit=True, allowed_scopes=()),
        RoleInfo("member", "Membro", implicit=True, allowed_scopes=()),
        RoleInfo("volunteer", "Voluntário", allowed_scopes=("church", "ministry", "event", "course_class")),
        RoleInfo("cell_leader", "Líder de MER HOME", requires_mfa=True, allowed_scopes=("cell",)),
        RoleInfo("supervisor", "Supervisor de MER HOME", requires_mfa=True, allowed_scopes=("network", "supervision")),
        RoleInfo("ministry_leader", "Líder de ministério", requires_mfa=True, allowed_scopes=("ministry",)),
        RoleInfo("secretary", "Secretaria", requires_mfa=True),
        RoleInfo("treasurer", "Tesouraria", sensitive=True, requires_mfa=True),
        RoleInfo("fiscal_council", "Conselho fiscal", sensitive=True, requires_mfa=True),
        RoleInfo("pastor", "Pastor", sensitive=True, requires_mfa=True),
        RoleInfo("senior_pastor", "Pastor presidente", sensitive=True, requires_mfa=True),
        RoleInfo("tech_admin", "Administrador técnico", requires_mfa=True),
    ]
}
assert tuple(ROLES) == ROLE_COLUMNS, "ROLES must follow the column order of the matrix"


def parse_cell(row_key: str, cell: str) -> list[Grant]:
    cell = cell.strip()
    if cell == "—":
        return []
    raw = []
    for token in cell.split():
        footnote = "".join(ch for ch in token if ch in "⁰¹²³⁴⁵⁶⁷⁸⁹").translate(SUPERSCRIPTS)
        notes = (int(footnote),) if footnote else ()
        token = "".join(ch for ch in token if ch not in "⁰¹²³⁴⁵⁶⁷⁸⁹")
        letter, _, suffix = token.partition("·")
        if letter not in ACTIONS or (suffix and suffix not in SUFFIX_REACH):
            raise ValueError(f"Célula inválida na matriz: {row_key} = {cell!r}")
        raw.append((letter, suffix, notes))
    inherited = raw[-1][1]
    return [
        Grant(f"{row_key}.{ACTIONS[letter]}", SUFFIX_REACH[suffix or inherited] if (suffix or inherited) else "church", notes) for letter, suffix, notes in raw
    ]


def _build() -> tuple[dict[str, list[Grant]], list[str]]:
    by_role: dict[str, list[Grant]] = {role: [] for role in ROLE_COLUMNS}
    permissions: set[str] = set()
    for row_key, (_label, cells) in MATRIX.items():
        for role, cell in zip(ROLE_COLUMNS, cells, strict=True):
            for grant in parse_cell(row_key, cell):
                by_role[role].append(grant)
                permissions.add(grant.permission)
    return by_role, sorted(permissions)


GRANTS_BY_ROLE, PERMISSIONS = _build()


def grants_for(role_key: str) -> list[Grant]:
    return GRANTS_BY_ROLE[role_key]
