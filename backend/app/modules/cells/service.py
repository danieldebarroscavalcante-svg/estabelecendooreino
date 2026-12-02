"""MER HOME groups, hierarchy, participants, leaders and join requests (milestone M3: F1-20, F1-22)."""

from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import br
from app.core.email import Email, render, send_email
from app.core.errors import bad_request, conflict, not_found
from app.core.time import local_tz, utcnow
from app.modules.access import service as access
from app.modules.access.service import AccessContext
from app.modules.cells.models import Cell, CellJoinRequest, CellMembership, CellNetwork, CellSupervision
from app.modules.church import service as church
from app.modules.identity.models import UserAccount
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people.models import Person

STATUSES = {"ativa", "multiplicando", "pausada"}
MEMBER_ROLES = {"participante": "Participante", "anfitriao": "Anfitrião", "auxiliar": "Auxiliar", "visitante": "Visitante"}
WEEKDAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
# The public map shows the point snapped to a grid of about 200 m (a few blocks),
# so a visitor finds the region without learning the host's house.
PUBLIC_GRID = Decimal("0.002")
JOIN_ACCEPTED_EMAIL = "cell_join_accepted"


def label(db: Session) -> str:
    info = church.get_church(db)
    return (info.settings or {}).get("cell_label", "MER HOME") if info else "MER HOME"


# --- reach ----------------------------------------------------------------------------------


def cell_ids_in_scope(db: Session, ctx: AccessContext, permission: str) -> set[int] | None:
    """Cells the caller reaches with ``permission``. None means every cell (whole church).

    A whole-church grant limited by a note does not count: the visitor's "V⁴" is the public map
    with an approximate point only (note 4), never the groups themselves.
    """
    if any(g.permission == permission and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church")) for g in ctx.grants):
        return None
    ids: set[int] = set()
    ids |= ctx.scope_ids(permission, "cell")
    supervisions = ctx.scope_ids(permission, "supervision")
    networks = ctx.scope_ids(permission, "network")
    if networks:
        supervisions |= set(db.scalars(select(CellSupervision.id).where(CellSupervision.network_id.in_(networks))))
    if supervisions:
        ids |= set(db.scalars(select(Cell.id).where(Cell.supervision_id.in_(supervisions))))
    if any(g.permission == permission and g.reach == "own" for g in ctx.grants):
        ids |= set(db.scalars(select(CellMembership.cell_id).where(CellMembership.person_id == ctx.person_id, CellMembership.left_on.is_(None))))
    return ids


def can_reach(db: Session, ctx: AccessContext, permission: str, cell: Cell) -> bool:
    scope = cell_ids_in_scope(db, ctx, permission)
    return scope is None or cell.id in scope


def people_in_scope(db: Session, ctx: AccessContext, permission: str) -> set[int] | None:
    """People the caller reaches through the cells (a leader sees the participants of their cell)."""
    scope = cell_ids_in_scope(db, ctx, permission)
    if scope is None:
        return None
    if not scope:
        return set()
    return set(db.scalars(select(CellMembership.person_id).where(CellMembership.cell_id.in_(scope), CellMembership.left_on.is_(None))))


# --- hierarchy ------------------------------------------------------------------------------


def networks(db: Session) -> list[CellNetwork]:
    return list(db.scalars(select(CellNetwork).order_by(CellNetwork.name)))


def supervisions(db: Session) -> list[CellSupervision]:
    return list(db.scalars(select(CellSupervision).order_by(CellSupervision.name)))


def save_network(db: Session, data: dict, network: CellNetwork | None = None) -> CellNetwork:
    name = (data.get("name") or (network.name if network else "")).strip()[:80]
    if len(name) < 2:
        raise bad_request("invalid_name", "Informe o nome da rede.")
    if network is None:
        network = CellNetwork(name=name)
        db.add(network)
    network.name = name
    if data.get("is_active") is not None:
        network.is_active = data["is_active"]
    db.flush()
    return network


def save_supervision(db: Session, data: dict, supervision: CellSupervision | None = None) -> CellSupervision:
    name = (data.get("name") or (supervision.name if supervision else "")).strip()[:80]
    if len(name) < 2:
        raise bad_request("invalid_name", "Informe o nome da supervisão.")
    if supervision is None:
        supervision = CellSupervision(name=name)
        db.add(supervision)
    supervision.name = name
    if "network_id" in data:
        if data["network_id"] is not None and db.get(CellNetwork, data["network_id"]) is None:
            raise bad_request("invalid_network", "Rede não encontrada.")
        supervision.network_id = data["network_id"]
    if data.get("is_active") is not None:
        supervision.is_active = data["is_active"]
    db.flush()
    return supervision


# --- cells ----------------------------------------------------------------------------------


def snap(value: Decimal) -> Decimal:
    return (value / PUBLIC_GRID).quantize(Decimal("1")) * PUBLIC_GRID


def list_cells(db: Session, scope: set[int] | None, include_paused: bool = True) -> list[Cell]:
    stmt = select(Cell)
    if scope is not None:
        stmt = stmt.where(Cell.id.in_(scope or {-1}))
    if not include_paused:
        stmt = stmt.where(Cell.status != "pausada")
    return list(db.scalars(stmt.order_by(Cell.meeting_weekday, Cell.meeting_time, Cell.name)))


def by_public_id(db: Session, public_id: str) -> Cell:
    uid = records._uuid(public_id)
    cell = db.scalar(select(Cell).where(Cell.public_id == uid)) if uid else None
    if cell is None:
        raise not_found("Grupo não encontrado.")
    return cell


def save_cell(db: Session, data: dict, cell: Cell | None = None) -> Cell:
    if cell is None:
        if not data.get("name") or data.get("meeting_weekday") is None or data.get("meeting_time") is None:
            raise bad_request("missing_field", "Informe nome, dia e horário do encontro.")
        cell = Cell(name="", meeting_weekday=0, meeting_time=time(20, 0), status="ativa", accepts_visitors=True)
        db.add(cell)
    if "name" in data and data["name"] is not None:
        name = " ".join(data["name"].split())[:80]
        if len(name) < 2:
            raise bad_request("invalid_name", "Informe o nome do grupo.")
        cell.name = name
    if data.get("meeting_weekday") is not None:
        if not 0 <= data["meeting_weekday"] <= 6:
            raise bad_request("invalid_weekday", "Dia da semana inválido.")
        cell.meeting_weekday = data["meeting_weekday"]
    if data.get("meeting_time") is not None:
        cell.meeting_time = data["meeting_time"]
    for column, size in (("description", 1000), ("street", 150), ("number", 20), ("complement", 100), ("district", 100), ("city", 100)):
        if column in data:
            cell_value = " ".join(str(data[column]).split())[:size] if data[column] else None
            setattr(cell, column, cell_value)
    if "cep" in data:
        cep = br.digits(data["cep"]) or None
        if cep is not None and len(cep) != 8:
            raise bad_request("invalid_cep", "CEP inválido. Use 8 números.")
        cell.cep = cep
    if "status" in data and data["status"] is not None:
        if data["status"] not in STATUSES:
            raise bad_request("invalid_status", "Situação inválida.")
        cell.status = data["status"]
    if data.get("accepts_visitors") is not None:
        cell.accepts_visitors = data["accepts_visitors"]
    if "supervision_id" in data:
        if data["supervision_id"] is not None and db.get(CellSupervision, data["supervision_id"]) is None:
            raise bad_request("invalid_supervision", "Supervisão não encontrada.")
        cell.supervision_id = data["supervision_id"]
    if "parent_cell_id" in data:
        if data["parent_cell_id"] is not None and (db.get(Cell, data["parent_cell_id"]) is None or data["parent_cell_id"] == cell.id):
            raise bad_request("invalid_parent", "Grupo de origem inválido.")
        cell.parent_cell_id = data["parent_cell_id"]
    if "location" in data:
        location = data["location"]
        if location is None:
            cell.latitude = cell.longitude = cell.public_latitude = cell.public_longitude = None
        else:
            lat, lon = Decimal(str(location["latitude"])), Decimal(str(location["longitude"]))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise bad_request("invalid_location", "Ponto inválido no mapa.")
            cell.latitude, cell.longitude = round(lat, 6), round(lon, 6)
            cell.public_latitude, cell.public_longitude = snap(lat), snap(lon)
    db.flush()
    return cell


# --- people in a cell -----------------------------------------------------------------------


@dataclass
class MemberRow:
    membership: CellMembership
    person: Person


def members(db: Session, cell: Cell) -> list[MemberRow]:
    rows = db.execute(
        select(CellMembership, Person)
        .join(Person, Person.id == CellMembership.person_id)
        .where(CellMembership.cell_id == cell.id, CellMembership.left_on.is_(None))
        .order_by(Person.full_name)
    ).all()
    return [MemberRow(m, p) for m, p in rows]


def active_membership(db: Session, cell: Cell, person_id: int) -> CellMembership | None:
    return db.scalar(select(CellMembership).where(CellMembership.cell_id == cell.id, CellMembership.person_id == person_id, CellMembership.left_on.is_(None)))


def add_member(db: Session, cell: Cell, person: Person, role: str = "participante", actor_account_id: int | None = None) -> CellMembership:
    if role not in MEMBER_ROLES:
        raise bad_request("invalid_role", "Função inválida no grupo.")
    if active_membership(db, cell, person.id) is not None:
        raise conflict("already_member", "Essa pessoa já participa desse grupo.")
    membership = CellMembership(cell_id=cell.id, person_id=person.id, role=role, joined_on=utcnow().astimezone(local_tz()).date())
    db.add(membership)
    db.flush()
    records.add_timeline(db, person.id, "celula", f"Entrou no {label(db)} {cell.name}", ref_type="cell", ref_id=cell.id, actor_account_id=actor_account_id)
    return membership


def remove_member(db: Session, cell: Cell, person: Person, actor_account_id: int | None = None) -> None:
    membership = active_membership(db, cell, person.id)
    if membership is None:
        raise not_found("Essa pessoa não participa desse grupo.")
    membership.left_on = utcnow().astimezone(local_tz()).date()
    db.flush()
    records.add_timeline(db, person.id, "celula", f"Saiu do {label(db)} {cell.name}", ref_type="cell", ref_id=cell.id, actor_account_id=actor_account_id)


def cells_of(db: Session, person_id: int) -> list[tuple[Cell, CellMembership]]:
    rows = db.execute(
        select(Cell, CellMembership)
        .join(CellMembership, CellMembership.cell_id == Cell.id)
        .where(CellMembership.person_id == person_id, CellMembership.left_on.is_(None))
        .order_by(Cell.name)
    ).all()
    return [(c, m) for c, m in rows]


# --- leaders --------------------------------------------------------------------------------


def _leader_assignments(db: Session, cell_ids: set[int]) -> list[tuple[int, int, Person]]:
    """(assignment_id, cell_id, person) of the active leaders of these cells."""
    holders = access.scoped_holders(db, "cell_leader", "cell", cell_ids)
    if not holders:
        return []
    people = dict(
        db.execute(select(UserAccount.id, Person).join(Person, Person.id == UserAccount.person_id).where(UserAccount.id.in_({h[2] for h in holders}))).all()
    )
    rows = [(assignment_id, cell_id, people[account_id]) for assignment_id, cell_id, account_id in holders if account_id in people]
    return sorted(rows, key=lambda row: row[2].full_name)


def leaders_by_cell(db: Session, cell_ids: set[int]) -> dict[int, list[Person]]:
    result: dict[int, list[Person]] = {}
    for _, cell_id, person in _leader_assignments(db, cell_ids):
        result.setdefault(cell_id, []).append(person)
    return result


def add_leader(db: Session, ctx: AccessContext, cell: Cell, person: Person, ip: str | None) -> None:
    """A leader is a role with the cell as scope. The person needs an account (they sign in with 2FA)."""
    account = db.scalar(select(UserAccount).where(UserAccount.person_id == person.id))
    if account is None:
        raise bad_request("no_account", "Essa pessoa ainda não entrou no app. Peça para ela entrar uma vez e tente de novo.")
    access.assign_role(db, ctx, account_id=account.id, role_key="cell_leader", scope_type="cell", scope_id=cell.id, ip=ip)
    if active_membership(db, cell, person.id) is None:
        add_member(db, cell, person, actor_account_id=ctx.account_id)


def remove_leader(db: Session, ctx: AccessContext, cell: Cell, person: Person, ip: str | None) -> None:
    for assignment_id, _, leader in _leader_assignments(db, {cell.id}):
        if leader.id == person.id:
            access.revoke_assignment(db, ctx, assignment_id, ip=ip)
            return
    raise not_found("Essa pessoa não lidera esse grupo.")


# --- join requests (F1-22) ------------------------------------------------------------------


def open_request(db: Session, cell: Cell, person: Person, message: str | None) -> CellJoinRequest:
    if cell.status == "pausada" or not cell.accepts_visitors:
        raise conflict("not_accepting", "Este grupo não está recebendo pessoas novas agora. Escolha outro no mapa.")
    if active_membership(db, cell, person.id) is not None:
        raise conflict("already_member", "Você já participa deste grupo.")
    pending = db.scalar(
        select(CellJoinRequest).where(CellJoinRequest.cell_id == cell.id, CellJoinRequest.person_id == person.id, CellJoinRequest.status == "pendente")
    )
    if pending is not None:
        return pending
    request = CellJoinRequest(cell_id=cell.id, person_id=person.id, message=(message or "").strip()[:500] or None)
    db.add(request)
    db.flush()
    records.add_timeline(db, person.id, "celula", f"Pediu para participar do {label(db)} {cell.name}", ref_type="cell", ref_id=cell.id)
    return request


def requests_for(db: Session, scope: set[int] | None, status: str = "pendente") -> list[tuple[CellJoinRequest, Cell, Person]]:
    stmt = (
        select(CellJoinRequest, Cell, Person)
        .join(Cell, Cell.id == CellJoinRequest.cell_id)
        .join(Person, Person.id == CellJoinRequest.person_id)
        .where(CellJoinRequest.status == status)
    )
    if scope is not None:
        stmt = stmt.where(CellJoinRequest.cell_id.in_(scope or {-1}))
    return [(r, c, p) for r, c, p in db.execute(stmt.order_by(CellJoinRequest.created_at.desc()))]


def get_request(db: Session, public_id: str) -> CellJoinRequest:
    uid = records._uuid(public_id)
    request = db.scalar(select(CellJoinRequest).where(CellJoinRequest.public_id == uid)) if uid else None
    if request is None:
        raise not_found("Pedido não encontrado.")
    if request.status != "pendente":
        raise conflict("already_resolved", "Esse pedido já foi respondido.")
    return request


def address_text(cell: Cell) -> str:
    parts = [f"{cell.street}, {cell.number}" if cell.street and cell.number else cell.street, cell.complement, cell.district, cell.city]
    return " · ".join(p for p in parts if p) or "Endereço a combinar com o líder"


def accept(db: Session, request: CellJoinRequest, actor_account_id: int | None) -> CellMembership:
    cell = db.get(Cell, request.cell_id)
    person = db.get(Person, request.person_id)
    assert cell is not None and person is not None
    membership = active_membership(db, cell, person.id) or add_member(db, cell, person, actor_account_id=actor_account_id)
    request.status = "aceito"
    request.resolved_by_account_id = actor_account_id
    request.resolved_at = utcnow()
    if person.email:
        outbox.enqueue(db, JOIN_ACCEPTED_EMAIL, {"to": person.email, "cell_id": cell.id, "person_id": person.id})
    db.flush()
    return membership


def forward(db: Session, request: CellJoinRequest, target: Cell, actor_account_id: int | None) -> CellJoinRequest:
    if target.id == request.cell_id:
        raise bad_request("same_cell", "Escolha outro grupo.")
    person = db.get(Person, request.person_id)
    assert person is not None
    request.status = "encaminhado"
    request.forwarded_to_cell_id = target.id
    request.resolved_by_account_id = actor_account_id
    request.resolved_at = utcnow()
    db.flush()
    return open_request(db, target, person, request.message)


def decline(db: Session, request: CellJoinRequest, actor_account_id: int | None) -> None:
    request.status = "recusado"
    request.resolved_by_account_id = actor_account_id
    request.resolved_at = utcnow()
    db.flush()


@outbox.handler(JOIN_ACCEPTED_EMAIL)
def _send_accepted(db: Session, payload: dict) -> None:
    cell = db.get(Cell, payload["cell_id"])
    person = db.get(Person, payload["person_id"])
    if cell is None or person is None or person.anonymized_at is not None:
        return
    leaders = leaders_by_cell(db, {cell.id}).get(cell.id, [])
    name = label(db)
    paragraphs = [
        f"Que alegria! O {name} {cell.name} recebeu seu pedido e espera você.",
        f"Encontro: {WEEKDAYS[cell.meeting_weekday].lower()}, às {cell.meeting_time:%Hh%M}".replace("h00", "h") + ".",
        f"Endereço: {address_text(cell)}.",
    ]
    if leaders:
        paragraphs.append(f"Quem lidera: {', '.join(p.display_name.split()[0] for p in leaders)}.")
    paragraphs.append("Este endereço é a casa de uma família da igreja. Por favor, não compartilhe.")
    text, html = render(f"Bem-vindo ao {name}", paragraphs)
    send_email(Email(to=payload["to"], subject=f"Seu pedido para o {name} {cell.name} foi aceito", text=text, html=html))


def meeting_label(cell: Cell) -> str:
    return f"{WEEKDAYS[cell.meeting_weekday]}, {cell.meeting_time:%Hh%M}".replace("h00", "h")


def cell_name(db: Session, cell_id: int | None) -> str | None:
    cell = db.get(Cell, cell_id) if cell_id else None
    return cell.name if cell else None


# --- numbers for the health dashboard (F1-40) -----------------------------------------------


def status_counts(db: Session, cell_ids: set[int] | None) -> dict[str, int]:
    query = select(Cell.status, func.count()).group_by(Cell.status)
    if cell_ids is not None:
        query = query.where(Cell.id.in_(cell_ids))
    return {status: count for status, count in db.execute(query)}


def with_status(db: Session, status: str, cell_ids: set[int] | None) -> list[Cell]:
    query = select(Cell).where(Cell.status == status).order_by(Cell.name)
    if cell_ids is not None:
        query = query.where(Cell.id.in_(cell_ids))
    return list(db.scalars(query))


# --- data retention (LGPD, 12 months) ---------------------------------------------------------


def people_active_since(db: Session, cutoff: datetime) -> set[int]:
    """People in a group now, who left it since ``cutoff`` or who asked to join since then."""
    day = cutoff.date()
    members = select(CellMembership.person_id).where((CellMembership.left_on.is_(None)) | (CellMembership.left_on >= day))
    asked = select(CellJoinRequest.person_id).where(CellJoinRequest.created_at >= cutoff)
    return set(db.scalars(members)) | set(db.scalars(asked))
