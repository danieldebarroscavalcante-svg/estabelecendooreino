"""Ministries, functions, members and leaders (milestone M4: F1-24)."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.core.time import local_tz, utcnow
from app.modules.access import service as access
from app.modules.access.service import AccessContext
from app.modules.identity.models import UserAccount
from app.modules.ministries.models import Ministry, MinistryFunction, MinistryMemberFunction, MinistryMembership
from app.modules.people import records
from app.modules.people.models import Person

# Answers of Phase 0 (docs/fase-0/10-dados-iniciais.md). Functions only where the answers name them.
SEED = [
    ("MER KIDS", "Infantil", []),
    ("SERMÃO", "Assistência social", []),
    ("JOVENS CONECTADOS", "Jovens", []),
    ("MER TEENS", "Adolescentes", []),
    ("DIACONIA", "Serviços: recepção e check-in nos cultos", ["Recepção", "Check-in"]),
    ("LOUVOR MER", "Louvor", ["Voz", "Instrumentos", "Som"]),
]


def _today():
    return utcnow().astimezone(local_tz()).date()


def ensure_ministries(db: Session) -> None:
    if db.scalar(select(Ministry.id).limit(1)) is not None:
        return
    for name, description, functions in SEED:
        ministry = Ministry(name=name, description=description, kind="ministerio")
        db.add(ministry)
        db.flush()
        for function in functions:
            db.add(MinistryFunction(ministry_id=ministry.id, name=function))
    db.flush()


# --- reach ----------------------------------------------------------------------------------


def ministry_ids_in_scope(db: Session, ctx: AccessContext, permission: str, include_own: bool = True) -> set[int] | None:
    """Ministries reached with ``permission``. None means all (a whole-church grant without notes).

    ``include_own`` adds the ministries the caller serves in when the grant has reach "own".
    """
    if any(g.permission == permission and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church")) for g in ctx.grants):
        return None
    ids = set(ctx.scope_ids(permission, "ministry"))
    if ids:
        # A leader of a ministry also reaches its departments.
        ids |= set(db.scalars(select(Ministry.id).where(Ministry.parent_id.in_(ids))))
    if include_own and any(g.permission == permission and g.reach == "own" for g in ctx.grants):
        ids |= set(
            db.scalars(select(MinistryMembership.ministry_id).where(MinistryMembership.person_id == ctx.person_id, MinistryMembership.left_on.is_(None)))
        )
    return ids


def can_reach(db: Session, ctx: AccessContext, permission: str, ministry: Ministry) -> bool:
    scope = ministry_ids_in_scope(db, ctx, permission)
    return scope is None or ministry.id in scope


def people_in_scope(db: Session, ctx: AccessContext, permission: str) -> set[int] | None:
    """People the caller reaches through ministries (a ministry leader sees the members of the ministry)."""
    scope = ministry_ids_in_scope(db, ctx, permission)
    if scope is None:
        return None
    if not scope:
        return set()
    return set(db.scalars(select(MinistryMembership.person_id).where(MinistryMembership.ministry_id.in_(scope), MinistryMembership.left_on.is_(None))))


# --- ministries and functions ---------------------------------------------------------------


def list_ministries(db: Session, scope: set[int] | None) -> list[Ministry]:
    stmt = select(Ministry)
    if scope is not None:
        stmt = stmt.where(Ministry.id.in_(scope or {-1}))
    return list(db.scalars(stmt.order_by(Ministry.parent_id.is_not(None), Ministry.name)))


def by_public_id(db: Session, public_id: str) -> Ministry:
    uid = records._uuid(public_id)
    ministry = db.scalar(select(Ministry).where(Ministry.public_id == uid)) if uid else None
    if ministry is None:
        raise not_found("Ministério não encontrado.")
    return ministry


def save_ministry(db: Session, data: dict, ministry: Ministry | None = None) -> Ministry:
    if ministry is None:
        name = " ".join((data.get("name") or "").split())[:80]
        if len(name) < 2:
            raise bad_request("invalid_name", "Informe o nome do ministério.")
        ministry = Ministry(name=name, kind="ministerio", is_active=True)
        db.add(ministry)
    if data.get("name"):
        ministry.name = " ".join(data["name"].split())[:80]
    if "description" in data:
        ministry.description = (data["description"] or "").strip()[:500] or None
    if data.get("is_active") is not None:
        ministry.is_active = data["is_active"]
    if "parent_id" in data:
        parent_id = data["parent_id"]
        if parent_id is not None:
            parent = db.get(Ministry, parent_id)
            if parent is None or parent.id == ministry.id or parent.parent_id is not None:
                raise bad_request("invalid_parent", "Um departamento fica dentro de um ministério (só um nível).")
        ministry.parent_id = parent_id
        ministry.kind = "departamento" if parent_id else "ministerio"
    db.flush()
    return ministry


def functions(db: Session, ministry_id: int, active_only: bool = True) -> list[MinistryFunction]:
    stmt = select(MinistryFunction).where(MinistryFunction.ministry_id == ministry_id)
    if active_only:
        stmt = stmt.where(MinistryFunction.is_active.is_(True))
    return list(db.scalars(stmt.order_by(MinistryFunction.name)))


def save_function(db: Session, ministry: Ministry, data: dict, function: MinistryFunction | None = None) -> MinistryFunction:
    name = " ".join((data.get("name") or (function.name if function else "")).split())[:60]
    if len(name) < 2:
        raise bad_request("invalid_name", "Informe o nome da função.")
    clash = db.scalar(select(MinistryFunction.id).where(MinistryFunction.ministry_id == ministry.id, MinistryFunction.name == name))
    if clash is not None and (function is None or clash != function.id):
        raise conflict("function_exists", "Esse ministério já tem uma função com esse nome.")
    if function is None:
        function = MinistryFunction(ministry_id=ministry.id, name=name, is_active=True)
        db.add(function)
    function.name = name
    if data.get("is_active") is not None:
        function.is_active = data["is_active"]
    db.flush()
    return function


def ministry_by_id(db: Session, ministry_id: int) -> Ministry | None:
    return db.get(Ministry, ministry_id)


def function_by_id(db: Session, function_id: int) -> MinistryFunction | None:
    return db.get(MinistryFunction, function_id)


def function_by_public_id(db: Session, ministry: Ministry, public_id: str) -> MinistryFunction:
    uid = records._uuid(public_id)
    function = db.scalar(select(MinistryFunction).where(MinistryFunction.public_id == uid, MinistryFunction.ministry_id == ministry.id)) if uid else None
    if function is None:
        raise not_found("Função não encontrada.")
    return function


# --- members --------------------------------------------------------------------------------


@dataclass
class Member:
    membership: MinistryMembership
    person: Person
    functions: list[MinistryFunction]


def active_membership(db: Session, ministry: Ministry, person_id: int) -> MinistryMembership | None:
    return db.scalar(
        select(MinistryMembership).where(
            MinistryMembership.ministry_id == ministry.id, MinistryMembership.person_id == person_id, MinistryMembership.left_on.is_(None)
        )
    )


def _set_functions(db: Session, ministry: Ministry, membership: MinistryMembership, function_ids: list[int]) -> None:
    valid = {f.id for f in functions(db, ministry.id)}
    if set(function_ids) - valid:
        raise bad_request("invalid_function", "Função inválida para este ministério.")
    current = {row.function_id: row for row in db.scalars(select(MinistryMemberFunction).where(MinistryMemberFunction.membership_id == membership.id))}
    for function_id, row in current.items():
        if function_id not in function_ids:
            db.delete(row)
    for function_id in set(function_ids) - set(current):
        db.add(MinistryMemberFunction(membership_id=membership.id, function_id=function_id))
    db.flush()


def add_member(db: Session, ministry: Ministry, person: Person, function_ids: list[int], actor_account_id: int | None) -> MinistryMembership:
    if active_membership(db, ministry, person.id) is not None:
        raise conflict("already_member", "Essa pessoa já serve nesse ministério.")
    membership = MinistryMembership(ministry_id=ministry.id, person_id=person.id, joined_on=_today())
    db.add(membership)
    db.flush()
    _set_functions(db, ministry, membership, function_ids)
    records.add_timeline(
        db, person.id, "ministerio", f"Começou a servir no {ministry.name}", ref_type="ministry", ref_id=ministry.id, actor_account_id=actor_account_id
    )
    return membership


def update_member(db: Session, ministry: Ministry, person: Person, function_ids: list[int]) -> None:
    membership = active_membership(db, ministry, person.id)
    if membership is None:
        raise not_found("Essa pessoa não serve nesse ministério.")
    _set_functions(db, ministry, membership, function_ids)


def remove_member(db: Session, ministry: Ministry, person: Person, actor_account_id: int | None) -> None:
    membership = active_membership(db, ministry, person.id)
    if membership is None:
        raise not_found("Essa pessoa não serve nesse ministério.")
    membership.left_on = _today()
    db.flush()
    records.add_timeline(
        db, person.id, "ministerio", f"Deixou de servir no {ministry.name}", ref_type="ministry", ref_id=ministry.id, actor_account_id=actor_account_id
    )


def members(db: Session, ministry: Ministry) -> list[Member]:
    rows = db.execute(
        select(MinistryMembership, Person)
        .join(Person, Person.id == MinistryMembership.person_id)
        .where(MinistryMembership.ministry_id == ministry.id, MinistryMembership.left_on.is_(None))
        .order_by(Person.full_name)
    ).all()
    by_member: dict[int, list[MinistryFunction]] = {}
    if rows:
        links = db.execute(
            select(MinistryMemberFunction.membership_id, MinistryFunction)
            .join(MinistryFunction, MinistryFunction.id == MinistryMemberFunction.function_id)
            .where(MinistryMemberFunction.membership_id.in_([m.id for m, _ in rows]))
            .order_by(MinistryFunction.name)
        ).all()
        for membership_id, function in links:
            by_member.setdefault(membership_id, []).append(function)
    return [Member(m, p, by_member.get(m.id, [])) for m, p in rows]


def ministries_of(db: Session, person_id: int) -> list[Ministry]:
    return list(
        db.scalars(
            select(Ministry)
            .join(MinistryMembership, MinistryMembership.ministry_id == Ministry.id)
            .where(MinistryMembership.person_id == person_id, MinistryMembership.left_on.is_(None))
            .order_by(Ministry.name)
        )
    )


def serving(db: Session, person_ids: set[int]) -> set[int]:
    """Who among ``person_ids`` serves in some ministry (a step of the journey)."""
    if not person_ids:
        return set()
    return set(db.scalars(select(MinistryMembership.person_id).where(MinistryMembership.person_id.in_(person_ids), MinistryMembership.left_on.is_(None))))


# --- leaders --------------------------------------------------------------------------------


def leaders_by_ministry(db: Session, ministry_ids: set[int]) -> dict[int, list[tuple[int, Person]]]:
    """{ministry_id: [(assignment_id, person)]} of the active ministry leaders."""
    holders = access.scoped_holders(db, "ministry_leader", "ministry", ministry_ids)
    if not holders:
        return {}
    people = dict(
        db.execute(select(UserAccount.id, Person).join(Person, Person.id == UserAccount.person_id).where(UserAccount.id.in_({h[2] for h in holders}))).all()
    )
    result: dict[int, list[tuple[int, Person]]] = {}
    for assignment_id, ministry_id, account_id in holders:
        if account_id in people:
            result.setdefault(ministry_id, []).append((assignment_id, people[account_id]))
    return result


def add_leader(db: Session, ctx: AccessContext, ministry: Ministry, person: Person, ip: str | None) -> None:
    account = db.scalar(select(UserAccount).where(UserAccount.person_id == person.id))
    if account is None:
        raise bad_request("no_account", "Essa pessoa ainda não entrou no app. Peça para ela entrar uma vez e tente de novo.")
    access.assign_role(db, ctx, account_id=account.id, role_key="ministry_leader", scope_type="ministry", scope_id=ministry.id, ip=ip)
    if active_membership(db, ministry, person.id) is None:
        add_member(db, ministry, person, [], ctx.account_id)


def remove_leader(db: Session, ctx: AccessContext, ministry: Ministry, person: Person, ip: str | None) -> None:
    for assignment_id, leader in leaders_by_ministry(db, {ministry.id}).get(ministry.id, []):
        if leader.id == person.id:
            access.revoke_assignment(db, ctx, assignment_id, ip=ip)
            return
    raise not_found("Essa pessoa não lidera esse ministério.")
