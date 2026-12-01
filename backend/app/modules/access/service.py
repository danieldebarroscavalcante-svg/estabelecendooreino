from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, bad_request, forbidden, not_found
from app.core.time import utcnow
from app.modules.access.catalog import ROLES, grants_for
from app.modules.access.models import Role, RoleAssignment
from app.modules.audit import service as audit


@dataclass(frozen=True)
class ScopedGrant:
    permission: str
    reach: str
    scope_type: str
    scope_id: int | None
    notes: tuple[int, ...]
    role: str


@dataclass
class AccessContext:
    account_id: int
    person_id: int
    roles: list[str]
    grants: list[ScopedGrant]
    mfa_verified: bool
    # Roles the account holds but cannot use in this session, because it did not pass 2FA.
    roles_waiting_mfa: list[str] = field(default_factory=list)
    legal_pending: bool = False

    def _matching(self, permission: str) -> list[ScopedGrant]:
        return [g for g in self.grants if g.permission == permission]

    def has_any(self, permission: str) -> bool:
        return bool(self._matching(permission))

    def can(
        self,
        permission: str,
        *,
        owner_person_id: int | None = None,
        scope: tuple[str, int] | None = None,
    ) -> bool:
        for g in self._matching(permission):
            if g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church"):
                return True
            if g.reach == "own" and owner_person_id is not None and owner_person_id == self.person_id:
                return True
            if g.reach == "assignment" and scope is not None and scope == (g.scope_type, g.scope_id):
                return True
        return False

    def unrestricted(self, permission: str) -> bool:
        """Has the permission without any note limiting it (for example, a supervisor sees only that a contact happened)."""
        return any(not g.notes for g in self._matching(permission))

    def church_wide(self, permission: str) -> bool:
        return any(g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church") for g in self._matching(permission))

    def scope_ids(self, permission: str, scope_type: str) -> set[int]:
        return {g.scope_id for g in self._matching(permission) if g.reach == "assignment" and g.scope_type == scope_type and g.scope_id is not None}

    def notes(self, permission: str) -> set[int]:
        """Notes that limit the grant (for example 10 = aggregates only). Empty if any grant is unrestricted."""
        matching = self._matching(permission)
        if any(not g.notes for g in matching):
            return set()
        return {n for g in matching for n in g.notes}

    def permissions_summary(self) -> dict[str, list[str]]:
        summary: dict[str, set[str]] = {}
        for g in self.grants:
            summary.setdefault(g.permission, set()).add(g.reach if g.reach != "assignment" else f"{g.scope_type}:{g.scope_id}")
        return {k: sorted(v) for k, v in sorted(summary.items())}


def ensure_roles(db: Session) -> None:
    """Create or update the role rows from the catalog. Safe to run many times."""
    existing = {r.key: r for r in db.scalars(select(Role))}
    for info in ROLES.values():
        role = existing.get(info.key) or Role(key=info.key)
        role.name = info.name
        role.is_sensitive = info.sensitive
        role.requires_mfa = info.requires_mfa
        role.is_implicit = info.implicit
        role.allowed_scopes = list(info.allowed_scopes)
        db.add(role)
    db.flush()


def _active_assignments(db: Session, account_id: int, at: datetime | None = None):
    now = at or utcnow()
    stmt = (
        select(RoleAssignment, Role)
        .join(Role, Role.id == RoleAssignment.role_id)
        .where(
            RoleAssignment.account_id == account_id,
            RoleAssignment.status == "active",
            RoleAssignment.starts_at <= now,
            or_(RoleAssignment.ends_at.is_(None), RoleAssignment.ends_at > now),
        )
    )
    return db.execute(stmt).all()


def requires_mfa(db: Session, account_id: int) -> bool:
    return any(role.requires_mfa for _, role in _active_assignments(db, account_id))


def build_context(db: Session, *, account_id: int, person_id: int, is_member: bool, mfa_verified: bool, legal_pending: bool) -> AccessContext:
    implicit = "member" if is_member else "visitor"
    roles = [implicit]
    grants = [ScopedGrant(g.permission, g.reach, "church", None, g.notes, implicit) for g in grants_for(implicit)]
    waiting: list[str] = []
    for assignment, role in _active_assignments(db, account_id):
        if role.requires_mfa and not mfa_verified:
            waiting.append(role.key)
            continue
        roles.append(role.key)
        grants.extend(ScopedGrant(g.permission, g.reach, assignment.scope_type, assignment.scope_id, g.notes, role.key) for g in grants_for(role.key))
    return AccessContext(
        account_id=account_id,
        person_id=person_id,
        roles=sorted(set(roles)),
        grants=grants,
        mfa_verified=mfa_verified,
        roles_waiting_mfa=sorted(set(waiting)),
        legal_pending=legal_pending,
    )


def list_assignments(db: Session, account_id: int | None = None) -> list[tuple[RoleAssignment, Role]]:
    stmt = select(RoleAssignment, Role).join(Role, Role.id == RoleAssignment.role_id).order_by(RoleAssignment.created_at.desc())
    if account_id is not None:
        stmt = stmt.where(RoleAssignment.account_id == account_id)
    return list(db.execute(stmt).all())


def assign_role(
    db: Session,
    ctx: AccessContext,
    *,
    account_id: int,
    role_key: str,
    scope_type: str = "church",
    scope_id: int | None = None,
    ends_at: datetime | None = None,
    ip: str | None = None,
) -> RoleAssignment:
    info = ROLES.get(role_key)
    if info is None or info.implicit:
        raise bad_request("invalid_role", "Esse papel não pode ser atribuído.")
    if scope_type not in info.allowed_scopes:
        raise bad_request("invalid_scope", f"O papel {info.name} não aceita o escopo {scope_type}.")
    if (scope_type == "church") != (scope_id is None):
        raise bad_request("invalid_scope", "Informe o escopo (exceto para a igreja inteira).")
    role = db.scalar(select(Role).where(Role.key == role_key))
    if role is None:
        raise not_found("Papel não encontrado.")
    duplicate = db.scalar(
        select(RoleAssignment).where(
            RoleAssignment.account_id == account_id,
            RoleAssignment.role_id == role.id,
            RoleAssignment.scope_type == scope_type,
            RoleAssignment.scope_id.is_(None) if scope_id is None else RoleAssignment.scope_id == scope_id,
            RoleAssignment.status.in_(["active", "pending"]),
        )
    )
    if duplicate is not None:
        raise AppError(409, "duplicate_assignment", "Essa pessoa já tem esse papel nesse escopo.")

    # Sensitive roles wait for the senior pastor. The senior pastor may approve right away when
    # assigning to someone else, but nobody approves a role for themselves.
    approve_now = not role.is_sensitive or ("senior_pastor" in ctx.roles and account_id != ctx.account_id)
    assignment = RoleAssignment(
        account_id=account_id,
        role_id=role.id,
        scope_type=scope_type,
        scope_id=scope_id,
        ends_at=ends_at,
        status="active" if approve_now else "pending",
        requested_by_account_id=ctx.account_id,
        approved_by_account_id=ctx.account_id if approve_now else None,
        approved_at=utcnow() if approve_now else None,
    )
    db.add(assignment)
    db.flush()
    audit.record(
        db,
        actor_account_id=ctx.account_id,
        action="role.assign" if approve_now else "role.request",
        entity="role_assignment",
        entity_id=assignment.id,
        sensitivity="acesso",
        ip=ip,
        details={"role": role_key, "account_id": account_id, "scope_type": scope_type, "scope_id": scope_id},
    )
    return assignment


def approve_assignment(db: Session, ctx: AccessContext, assignment_id: int, ip: str | None = None) -> RoleAssignment:
    if "senior_pastor" not in ctx.roles:
        raise forbidden("Só o pastor presidente aprova papéis sensíveis.")
    assignment = db.get(RoleAssignment, assignment_id)
    if assignment is None:
        raise not_found("Atribuição não encontrada.")
    if assignment.status != "pending":
        raise AppError(409, "not_pending", "Essa atribuição não está pendente.")
    if assignment.account_id == ctx.account_id:
        raise forbidden("Ninguém aprova um papel para si mesmo.")
    assignment.status = "active"
    assignment.approved_by_account_id = ctx.account_id
    assignment.approved_at = utcnow()
    audit.record(db, actor_account_id=ctx.account_id, action="role.approve", entity="role_assignment", entity_id=assignment.id, sensitivity="acesso", ip=ip)
    return assignment


def revoke_assignment(db: Session, ctx: AccessContext, assignment_id: int, ip: str | None = None) -> RoleAssignment:
    assignment = db.get(RoleAssignment, assignment_id)
    if assignment is None:
        raise not_found("Atribuição não encontrada.")
    if assignment.status == "revoked":
        return assignment
    role = db.get(Role, assignment.role_id)
    if role is not None and role.is_sensitive and "senior_pastor" not in ctx.roles:
        raise forbidden("Só o pastor presidente remove papéis sensíveis.")
    if role is not None and role.is_sensitive and assignment.account_id == ctx.account_id and assignment.status == "active":
        raise forbidden("Você não pode remover um papel sensível de si mesmo. Peça a outro pastor presidente.")
    if role is not None and role.key == "senior_pastor" and assignment.status == "active" and _active_count(db, role.id) <= 1:
        raise AppError(409, "last_senior_pastor", "A igreja precisa de ao menos um pastor presidente ativo.")
    assignment.status = "revoked"
    assignment.revoked_at = utcnow()
    assignment.revoked_by_account_id = ctx.account_id
    audit.record(db, actor_account_id=ctx.account_id, action="role.revoke", entity="role_assignment", entity_id=assignment.id, sensitivity="acesso", ip=ip)
    return assignment


def _active_count(db: Session, role_id: int) -> int:
    return len(db.scalars(select(RoleAssignment.id).where(RoleAssignment.role_id == role_id, RoleAssignment.status == "active")).all())


def bootstrap_senior_pastor(db: Session, account_id: int) -> RoleAssignment:
    """First senior pastor, created from the command line on a new installation only."""
    role = db.scalar(select(Role).where(Role.key == "senior_pastor"))
    assert role is not None
    assignment = RoleAssignment(account_id=account_id, role_id=role.id, scope_type="church", status="active", approved_at=utcnow())
    db.add(assignment)
    db.flush()
    audit.record(db, actor_account_id=None, action="role.bootstrap", entity="role_assignment", entity_id=assignment.id, sensitivity="acesso")
    return assignment


def has_active_senior_pastor(db: Session) -> bool:
    role = db.scalar(select(Role).where(Role.key == "senior_pastor"))
    if role is None:
        return False
    return db.scalar(select(RoleAssignment.id).where(RoleAssignment.role_id == role.id, RoleAssignment.status == "active").limit(1)) is not None


def scoped_holders(db: Session, role_key: str, scope_type: str, scope_ids: set[int]) -> list[tuple[int, int, int]]:
    """Active holders of a role within some scopes, as (assignment_id, scope_id, account_id)."""
    if not scope_ids:
        return []
    rows = db.execute(
        select(RoleAssignment.id, RoleAssignment.scope_id, RoleAssignment.account_id)
        .join(Role, Role.id == RoleAssignment.role_id)
        .where(Role.key == role_key, RoleAssignment.scope_type == scope_type, RoleAssignment.scope_id.in_(scope_ids), RoleAssignment.status == "active")
    ).all()
    return [(a, s, acc) for a, s, acc in rows]


def church_holders(db: Session, role_keys: set[str]) -> list[int]:
    """Accounts holding any of these roles for the whole church (for example, the pastors)."""
    rows = db.scalars(
        select(RoleAssignment.account_id)
        .join(Role, Role.id == RoleAssignment.role_id)
        .where(Role.key.in_(role_keys), RoleAssignment.scope_type == "church", RoleAssignment.status == "active")
        .order_by(RoleAssignment.id)
    )
    return list(dict.fromkeys(rows))
