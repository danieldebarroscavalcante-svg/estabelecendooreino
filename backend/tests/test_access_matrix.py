"""The permission matrix in code must match docs/fase-0/04-matriz-de-permissoes.md, cell by cell."""

from pathlib import Path

import pytest

from app.modules.access.catalog import GRANTS_BY_ROLE, PERMISSIONS, ROLES, Grant, parse_cell
from app.modules.access.matrix import MATRIX, ROLE_COLUMNS
from app.modules.access.service import AccessContext, ScopedGrant

DOC = Path(__file__).resolve().parents[2] / "docs" / "fase-0" / "04-matriz-de-permissoes.md"


def doc_matrix() -> dict[str, list[str]]:
    block = DOC.read_text(encoding="utf-8").split("## Matriz", 1)[1].split("## Notas", 1)[0]
    rows = [line for line in block.splitlines() if line.startswith("| ") and not line.startswith("| Módulo")]
    parsed = {}
    for line in rows:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        parsed[cells[0]] = cells[1:]
    return parsed


CELLS = [(row_key, role, index) for row_key in MATRIX for index, role in enumerate(ROLE_COLUMNS)]


@pytest.mark.skipif(not DOC.exists(), reason="documentação fora do pacote")
def test_document_has_the_same_rows_in_the_same_order():
    assert list(doc_matrix()) == [label for label, _ in MATRIX.values()]


@pytest.mark.skipif(not DOC.exists(), reason="documentação fora do pacote")
@pytest.mark.parametrize(("row_key", "role", "index"), CELLS, ids=[f"{r}-{c}" for r, c, _ in CELLS])
def test_cell_matches_document(row_key, role, index):
    label, cells = MATRIX[row_key]
    doc_cell = doc_matrix()[label][index]
    assert cells[index] == doc_cell
    assert parse_cell(row_key, cells[index]) == parse_cell(row_key, doc_cell)


def test_parser_reads_the_notation():
    assert parse_cell("x", "—") == []
    assert parse_cell("x", "V E X ⤓") == [Grant("x.read", "church"), Grant("x.write", "church"), Grant("x.delete", "church"), Grant("x.export", "church")]
    assert parse_cell("x", "V E·m") == [Grant("x.read", "assignment"), Grant("x.write", "assignment")]
    assert parse_cell("x", "E·p X·p ⤓·p") == [Grant("x.write", "own"), Grant("x.delete", "own"), Grant("x.export", "own")]
    assert parse_cell("x", "V¹⁰") == [Grant("x.read", "church", (10,))]
    assert parse_cell("x", "V E·p⁶") == [Grant("x.read", "own"), Grant("x.write", "own", (6,))]
    assert parse_cell("x", "V·m³") == [Grant("x.read", "assignment", (3,))]
    with pytest.raises(ValueError):
        parse_cell("x", "Z")


def test_roles_follow_the_rules_of_the_document():
    assert [k for k, r in ROLES.items() if r.sensitive] == ["treasurer", "fiscal_council", "pastor", "senior_pastor"]
    # "Todo papel a partir de líder de célula exige 2FA"
    assert {k for k, r in ROLES.items() if r.requires_mfa} == set(ROLE_COLUMNS) - {"visitor", "member", "volunteer"}
    assert all(p.count(".") == 1 for p in PERMISSIONS)


def test_pastoral_data_only_for_pastoral_roles():
    pastoral = {"pastoral_care.read", "counseling.read", "prayer_pastors.read"}
    full = {role for role, grants in GRANTS_BY_ROLE.items() for g in grants if g.permission in pastoral and not g.notes}
    assert full == {"pastor", "senior_pastor"}
    # Leaders touch pastoral care only through note 2: they register a contact, never read the notes.
    limited = {(role, g.notes) for role, grants in GRANTS_BY_ROLE.items() for g in grants if g.permission in pastoral and g.notes}
    assert limited == {("supervisor", (2,))}
    assert not any(g.permission.startswith(("pastoral_care", "counseling")) for g in GRANTS_BY_ROLE["tech_admin"])


def test_everyone_with_an_account_has_lgpd_rights():
    for role in ("visitor", "member"):
        permissions = {g.permission for g in GRANTS_BY_ROLE[role]}
        assert {"self_profile.export", "privacy_requests.write"} <= permissions


def context(grants: list[ScopedGrant]) -> AccessContext:
    return AccessContext(account_id=1, person_id=10, roles=["cell_leader"], grants=grants, mfa_verified=True)


def test_scope_is_respected():
    ctx = context(
        [ScopedGrant("cells.read", "assignment", "cell", 7, (), "cell_leader"), ScopedGrant("self_profile.write", "own", "church", None, (), "member")]
    )
    assert ctx.can("cells.read", scope=("cell", 7))
    assert not ctx.can("cells.read", scope=("cell", 8))
    assert not ctx.church_wide("cells.read")
    assert ctx.scope_ids("cells.read", "cell") == {7}
    assert ctx.can("self_profile.write", owner_person_id=10)
    assert not ctx.can("self_profile.write", owner_person_id=11)


def test_church_scope_assignment_is_church_wide():
    ctx = context([ScopedGrant("schedules.read", "assignment", "church", None, (), "volunteer")])
    assert ctx.church_wide("schedules.read")
    assert ctx.can("schedules.read", scope=("ministry", 3))


def test_notes_only_restrict_when_every_grant_has_them():
    restricted = context([ScopedGrant("all_giving.read", "church", "church", None, (10,), "pastor")])
    assert restricted.notes("all_giving.read") == {10}
    full = context([*restricted.grants, ScopedGrant("all_giving.read", "church", "church", None, (), "treasurer")])
    assert full.notes("all_giving.read") == set()
