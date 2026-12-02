"""Registration of people, families, custom fields and the timeline (milestone M2: F1-08, F1-09, F1-11)."""

import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core import br, crypto
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.modules.identity.models import UserAccount
from app.modules.people import service as base
from app.modules.people.models import CustomFieldDefinition, Household, HouseholdMember, Person, PersonStatus, TimelineEntry

GENDERS = {"feminino", "masculino"}
MARITAL = {"solteiro", "casado", "uniao_estavel", "divorciado", "viuvo"}
RELATIONS = {"responsavel": "Responsável", "conjuge": "Cônjuge", "filho": "Filho ou filha", "outro": "Outro"}
MANAGING_RELATIONS = {"responsavel", "conjuge"}
FIELD_TYPES = {"text", "number", "date", "boolean", "select"}

# Fields a person fills about themselves. Status and church dates are kept by the secretariat.
SELF_FIELDS = {
    "full_name",
    "social_name",
    "nickname",
    "birth_date",
    "gender",
    "cpf",
    "email",
    "phone",
    "cep",
    "street",
    "number",
    "complement",
    "district",
    "city",
    "state",
    "marital_status",
    "custom_fields",
}
STAFF_FIELDS = SELF_FIELDS | {"status_key", "baptism_date", "membership_date"}


# --- validation -----------------------------------------------------------------------------


def _clean_text(value: Any, max_len: int) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text[:max_len] or None


def _custom_values(db: Session, values: dict, current: dict) -> dict:
    definitions = {d.key: d for d in db.scalars(select(CustomFieldDefinition).where(CustomFieldDefinition.is_active.is_(True)))}
    result = dict(current or {})
    for key, value in values.items():
        definition = definitions.get(key)
        if definition is None:
            raise bad_request("unknown_field", "Campo adicional desconhecido.")
        if value in (None, ""):
            result.pop(key, None)
            continue
        label = definition.label
        if definition.field_type == "text":
            value = _clean_text(value, 500)
        elif definition.field_type == "number":
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise bad_request("invalid_field", f"{label}: informe um número.")
        elif definition.field_type == "boolean":
            if not isinstance(value, bool):
                raise bad_request("invalid_field", f"{label}: informe sim ou não.")
        elif definition.field_type == "date":
            try:
                value = date.fromisoformat(str(value)).isoformat()
            except ValueError:
                raise bad_request("invalid_field", f"{label}: informe uma data válida.") from None
        elif definition.field_type == "select" and value not in definition.options:
            raise bad_request("invalid_field", f"{label}: escolha uma das opções.")
        result[key] = value
    return result


def missing_required_fields(db: Session, person: Person) -> list[str]:
    required = db.scalars(select(CustomFieldDefinition).where(CustomFieldDefinition.is_active.is_(True), CustomFieldDefinition.required.is_(True)))
    values = person.custom_fields or {}
    return [d.label for d in required if values.get(d.key) in (None, "")]


def apply_changes(db: Session, person: Person, data: dict, *, allowed: set[str], actor_account_id: int | None) -> list[str]:
    """Validate and write the given fields. Returns the names of the fields that changed."""
    unknown = set(data) - allowed
    if unknown:
        raise forbidden("Você não pode alterar esses dados.")
    changed: list[str] = []

    def put(column: str, value: Any) -> None:
        if getattr(person, column) != value:
            setattr(person, column, value)
            changed.append(column)

    if "full_name" in data:
        name = _clean_text(data["full_name"], 150)
        if not name or len(name) < 3:
            raise bad_request("invalid_name", "Informe o nome completo.")
        put("full_name", name)
    for column, size in (("social_name", 150), ("nickname", 60), ("street", 150), ("number", 20), ("complement", 100), ("district", 100), ("city", 100)):
        if column in data:
            put(column, _clean_text(data[column], size))
    if "birth_date" in data:
        birth = data["birth_date"]
        if birth is not None and (birth > date.today() or birth.year < 1900):
            raise bad_request("invalid_birth_date", "Confira a data de nascimento.")
        put("birth_date", birth)
    for column in ("baptism_date", "membership_date"):
        if column in data:
            if data[column] is not None and data[column] > date.today():
                raise bad_request("invalid_date", "A data não pode estar no futuro.")
            put(column, data[column])
    if "gender" in data:
        if data["gender"] not in GENDERS | {None}:
            raise bad_request("invalid_gender", "Gênero inválido.")
        put("gender", data["gender"])
    if "marital_status" in data:
        if data["marital_status"] not in MARITAL | {None}:
            raise bad_request("invalid_marital_status", "Estado civil inválido.")
        put("marital_status", data["marital_status"])
    if "cpf" in data:
        cpf = br.digits(data["cpf"]) or None
        if cpf is not None:
            if not br.valid_cpf(cpf):
                raise bad_request("invalid_cpf", "CPF inválido. Confira os números.")
            other = db.scalar(select(Person.id).where(Person.cpf == cpf, Person.id != person.id))
            if other is not None:
                raise conflict("cpf_taken", "Esse CPF já está em outro cadastro. Procure a secretaria.")
        put("cpf", cpf)
    if "email" in data:
        email = (data["email"] or "").strip().lower() or None
        put("email", email)
    if "phone" in data:
        phone = br.normalize_phone(data["phone"]) if data["phone"] else None
        if data["phone"] and phone is None:
            raise bad_request("invalid_phone", "Telefone inválido. Use DDD e número, como (11) 91234-5678.")
        put("phone", phone)
    if "cep" in data:
        cep = br.digits(data["cep"]) or None
        if cep is not None and len(cep) != 8:
            raise bad_request("invalid_cep", "CEP inválido. Use 8 números.")
        put("cep", cep)
    if "state" in data:
        state = (data["state"] or "").strip().upper() or None
        if state is not None and state not in br.UFS:
            raise bad_request("invalid_state", "UF inválida.")
        put("state", state)
    if "custom_fields" in data:
        put("custom_fields", _custom_values(db, data["custom_fields"] or {}, person.custom_fields))
    if "status_key" in data:
        status = db.scalar(select(PersonStatus).where(PersonStatus.key == data["status_key"], PersonStatus.is_active.is_(True)))
        if status is None:
            raise bad_request("invalid_status", "Situação de cadastro inválida.")
        if status.id != person.status_id:
            old = db.get(PersonStatus, person.status_id)
            person.status_id = status.id
            changed.append("status")
            add_timeline(db, person.id, "situacao", f"Situação: {old.name if old else '?'} → {status.name}", actor_account_id=actor_account_id)
    db.flush()
    return changed


def create(db: Session, data: dict, *, allowed: set[str], actor_account_id: int | None, title: str = "Cadastro criado") -> Person:
    name = _clean_text(data.get("full_name"), 150)
    if not name or len(name) < 3:
        raise bad_request("invalid_name", "Informe o nome completo.")
    status_key = data.get("status_key") or "visitante"
    person = base.create_person(db, full_name=name, email=None, status_key=status_key)
    person.created_by_account_id = actor_account_id
    apply_changes(db, person, {k: v for k, v in data.items() if k not in {"full_name", "status_key"}}, allowed=allowed, actor_account_id=actor_account_id)
    add_timeline(db, person.id, "cadastro", title, actor_account_id=actor_account_id)
    return person


# --- search ---------------------------------------------------------------------------------


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def search(
    db: Session, q: str = "", status_key: str | None = None, limit: int = 50, offset: int = 0, only_ids: set[int] | None = None
) -> tuple[list[tuple[Person, PersonStatus]], int]:
    stmt = select(Person, PersonStatus).join(PersonStatus, PersonStatus.id == Person.status_id).where(Person.anonymized_at.is_(None))
    q = q.strip()
    if q:
        conditions = []
        for word in _fold(q).split():
            pattern = f"%{re.sub(r'[%_]', '', word)}%"
            conditions.append(
                or_(
                    func.unaccent(func.lower(Person.full_name)).like(pattern),
                    func.unaccent(func.lower(func.coalesce(Person.social_name, ""))).like(pattern),
                    func.unaccent(func.lower(func.coalesce(Person.nickname, ""))).like(pattern),
                    func.lower(func.coalesce(Person.email, "")).like(pattern),
                )
            )
        text_match = and_(*conditions)
        number = br.digits(q)
        alternatives = [text_match]
        if len(number) >= 4:
            alternatives.append(func.coalesce(Person.phone, "").like(f"%{number}%"))
        if len(number) == 11:
            alternatives.append(Person.cpf == number)
        stmt = stmt.where(or_(*alternatives))
    if status_key:
        stmt = stmt.where(PersonStatus.key == status_key)
    if only_ids is not None:
        stmt = stmt.where(Person.id.in_(only_ids or {-1}))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(func.unaccent(func.lower(Person.full_name)), Person.id).limit(limit).offset(offset)).all()
    return [(p, s) for p, s in rows], total


def _uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def by_public_id(db: Session, public_id: str) -> Person:
    person = db.scalar(select(Person).where(Person.public_id == _uuid(public_id), Person.anonymized_at.is_(None))) if _uuid(public_id) else None
    if person is None:
        raise not_found("Pessoa não encontrada.")
    return person


def has_account(db: Session, person_id: int) -> bool:
    return db.scalar(select(UserAccount.id).where(UserAccount.person_id == person_id)) is not None


# --- statuses and custom fields -------------------------------------------------------------


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", _fold(text)).strip("_")[:40]


def list_statuses(db: Session) -> list[PersonStatus]:
    return list(db.scalars(select(PersonStatus).order_by(PersonStatus.sort_order, PersonStatus.id)))


def save_status(db: Session, data: dict, status: PersonStatus | None = None) -> PersonStatus:
    if status is None:
        key = _slug(data.get("name") or "")
        if not key:
            raise bad_request("invalid_name", "Informe o nome da situação.")
        if db.scalar(select(PersonStatus.id).where(PersonStatus.key == key)):
            raise conflict("status_exists", "Já existe uma situação com esse nome.")
        if not _clean_text(data.get("name"), 60):
            raise bad_request("invalid_name", "Informe o nome da situação.")
        order = (db.scalar(select(func.max(PersonStatus.sort_order))) or 0) + 1
        status = PersonStatus(key=key, name="", sort_order=order)
        db.add(status)
    if "name" in data:
        name = _clean_text(data["name"], 60)
        if not name:
            raise bad_request("invalid_name", "Informe o nome da situação.")
        status.name = name
    for column in ("counts_as_member", "allows_login", "is_active", "sort_order"):
        if data.get(column) is not None:
            setattr(status, column, data[column])
    if status.key in {"visitante", "membro"} and status.is_active is False:
        raise bad_request("status_required", "Essa situação é usada pelo sistema e não pode ser desativada.")
    db.flush()
    return status


def list_fields(db: Session, active_only: bool = True) -> list[CustomFieldDefinition]:
    stmt = select(CustomFieldDefinition).order_by(CustomFieldDefinition.sort_order, CustomFieldDefinition.id)
    if active_only:
        stmt = stmt.where(CustomFieldDefinition.is_active.is_(True))
    return list(db.scalars(stmt))


def save_field(db: Session, data: dict, field: CustomFieldDefinition | None = None) -> CustomFieldDefinition:
    if field is None:
        if data.get("field_type") not in FIELD_TYPES:
            raise bad_request("invalid_type", "Tipo de campo inválido.")
        key = _slug(data.get("label") or "")
        if not key:
            raise bad_request("invalid_label", "Informe o nome do campo.")
        if db.scalar(select(CustomFieldDefinition.id).where(CustomFieldDefinition.key == key)):
            raise conflict("field_exists", "Já existe um campo com esse nome.")
        if data["field_type"] == "select" and not [o for o in data.get("options") or [] if _clean_text(o, 80)]:
            raise bad_request("options_required", "Informe as opções da lista.")
        order = (db.scalar(select(func.max(CustomFieldDefinition.sort_order))) or 0) + 1
        field = CustomFieldDefinition(key=key, label="", field_type=data["field_type"], options=[], sort_order=order)
        db.add(field)
    if "label" in data:
        label = _clean_text(data["label"], 80)
        if not label:
            raise bad_request("invalid_label", "Informe o nome do campo.")
        field.label = label
    if "options" in data and data["options"] is not None:
        options = [o for o in (_clean_text(x, 80) for x in data["options"]) if o]
        field.options = list(dict.fromkeys(options))
    if field.field_type == "select" and not field.options:
        raise bad_request("options_required", "Informe as opções da lista.")
    for column in ("required", "is_active", "sort_order"):
        if data.get(column) is not None:
            setattr(field, column, data[column])
    db.flush()
    return field


# --- families -------------------------------------------------------------------------------


@dataclass
class FamilyMember:
    person: Person
    relation: str
    has_account: bool


@dataclass
class Family:
    household: Household
    members: list[FamilyMember]


def families_of(db: Session, person_id: int) -> list[Family]:
    household_ids = list(db.scalars(select(HouseholdMember.household_id).where(HouseholdMember.person_id == person_id)))
    if not household_ids:
        return []
    rows = db.execute(
        select(Household, HouseholdMember, Person)
        .join(HouseholdMember, HouseholdMember.household_id == Household.id)
        .join(Person, Person.id == HouseholdMember.person_id)
        .where(Household.id.in_(household_ids))
        .order_by(Household.id, HouseholdMember.id)
    ).all()
    with_account = set(db.scalars(select(UserAccount.person_id).where(UserAccount.person_id.in_({p.id for _, _, p in rows}))))
    families: dict[int, Family] = {}
    for household, member, person in rows:
        family = families.setdefault(household.id, Family(household, []))
        family.members.append(FamilyMember(person, member.relation, person.id in with_account))
    return list(families.values())


def first_manager(db: Session, household_id: int) -> Person | None:
    """The adult who answers for the family: the responsible person, or else the spouse."""
    rows = db.execute(
        select(HouseholdMember.relation, Person)
        .join(Person, Person.id == HouseholdMember.person_id)
        .where(HouseholdMember.household_id == household_id, HouseholdMember.relation.in_(MANAGING_RELATIONS))
        .order_by(HouseholdMember.id)
    ).all()
    adults = [(relation, person) for relation, person in rows if not base.is_minor(person)]
    adults.sort(key=lambda row: row[0] != "responsavel")
    return adults[0][1] if adults else None


def set_relation(db: Session, household: Household, person: Person, relation: str) -> None:
    if relation not in RELATIONS:
        raise bad_request("invalid_relation", "Parentesco inválido.")
    member = db.scalar(select(HouseholdMember).where(HouseholdMember.household_id == household.id, HouseholdMember.person_id == person.id))
    if member is None:
        raise not_found("Essa pessoa não está nessa família.")
    member.relation = relation
    db.flush()


def household_by_public_id(db: Session, public_id: str) -> Household:
    household = db.scalar(select(Household).where(Household.public_id == _uuid(public_id))) if _uuid(public_id) else None
    if household is None:
        raise not_found("Família não encontrada.")
    return household


def member_relation(db: Session, household_id: int, person_id: int) -> str | None:
    return db.scalar(select(HouseholdMember.relation).where(HouseholdMember.household_id == household_id, HouseholdMember.person_id == person_id))


def manages(db: Session, manager_person_id: int, household_id: int) -> bool:
    return member_relation(db, household_id, manager_person_id) in MANAGING_RELATIONS


def manages_person(db: Session, manager_person_id: int, person_id: int) -> bool:
    """A family manager may edit dependents of the family that have no account of their own."""
    if has_account(db, person_id):
        return False
    managed = select(HouseholdMember.household_id).where(HouseholdMember.person_id == manager_person_id, HouseholdMember.relation.in_(MANAGING_RELATIONS))
    return db.scalar(select(HouseholdMember.id).where(HouseholdMember.person_id == person_id, HouseholdMember.household_id.in_(managed))) is not None


def family_name(person: Person) -> str:
    parts = person.full_name.split()
    return f"Família {parts[-1]}" if len(parts) > 1 else f"Família de {person.full_name}"


def create_household(db: Session, owner: Person, name: str | None = None, *, actor_account_id: int | None) -> Household:
    household = Household(name=_clean_text(name, 150) or family_name(owner))
    db.add(household)
    db.flush()
    add_member(db, household, owner, "responsavel", actor_account_id=actor_account_id)
    return household


def add_member(db: Session, household: Household, person: Person, relation: str, *, actor_account_id: int | None) -> HouseholdMember:
    if relation not in RELATIONS:
        raise bad_request("invalid_relation", "Parentesco inválido.")
    if member_relation(db, household.id, person.id) is not None:
        raise conflict("already_member", "Essa pessoa já está nessa família.")
    member = HouseholdMember(household_id=household.id, person_id=person.id, relation=relation)
    db.add(member)
    db.flush()
    add_timeline(db, person.id, "familia", f"Entrou na {household.name}", ref_type="household", ref_id=household.id, actor_account_id=actor_account_id)
    return member


def remove_member(db: Session, household: Household, person: Person, *, actor_account_id: int | None) -> None:
    member = db.scalar(select(HouseholdMember).where(HouseholdMember.household_id == household.id, HouseholdMember.person_id == person.id))
    if member is None:
        raise not_found("Essa pessoa não está nessa família.")
    remaining_managers = db.scalar(
        select(func.count())
        .select_from(HouseholdMember)
        .where(HouseholdMember.household_id == household.id, HouseholdMember.relation.in_(MANAGING_RELATIONS), HouseholdMember.person_id != person.id)
    )
    others = db.scalar(
        select(func.count()).select_from(HouseholdMember).where(HouseholdMember.household_id == household.id, HouseholdMember.person_id != person.id)
    )
    if member.relation in MANAGING_RELATIONS and others and not remaining_managers:
        raise bad_request("last_manager", "A família precisa de um responsável. Defina outro antes de sair.")
    db.delete(member)
    db.flush()
    add_timeline(db, person.id, "familia", f"Saiu da {household.name}", ref_type="household", ref_id=household.id, actor_account_id=actor_account_id)
    if not others:
        db.delete(household)
        db.flush()


# --- timeline -------------------------------------------------------------------------------


ENC_PREFIX = "enc:"
TIMELINE_CONTEXT = "timeline-pastoral"


def timeline_title(entry: TimelineEntry) -> str:
    """The readable title of an entry (pastoral ones are decrypted here, never written back)."""
    if entry.title.startswith(ENC_PREFIX):
        return crypto.decrypt(entry.title[len(ENC_PREFIX) :], context=TIMELINE_CONTEXT)
    return entry.title


def add_timeline(
    db: Session,
    person_id: int,
    kind: str,
    title: str,
    *,
    ref_type: str | None = None,
    ref_id: int | None = None,
    sensitivity: str = "geral",
    actor_account_id: int | None = None,
    occurred_at: datetime | None = None,
) -> TimelineEntry:
    # Counseling and prayer facts reveal beliefs, health or private life: they are stored encrypted (LGPD, art. 11).
    stored = f"{ENC_PREFIX}{crypto.encrypt(title[:200], context=TIMELINE_CONTEXT)}" if sensitivity == "pastoral" else title[:200]
    entry = TimelineEntry(
        person_id=person_id, kind=kind, title=stored, ref_type=ref_type, ref_id=ref_id, sensitivity=sensitivity, actor_account_id=actor_account_id
    )
    if occurred_at is not None:
        entry.occurred_at = occurred_at
    db.add(entry)
    db.flush()
    return entry


def timeline(db: Session, person_id: int, *, include_pastoral: bool, before_id: int | None = None, limit: int = 50) -> list[TimelineEntry]:
    stmt = select(TimelineEntry).where(TimelineEntry.person_id == person_id)
    if not include_pastoral:
        stmt = stmt.where(TimelineEntry.sensitivity != "pastoral")
    if before_id is not None:
        stmt = stmt.where(TimelineEntry.id < before_id)
    return list(db.scalars(stmt.order_by(TimelineEntry.occurred_at.desc(), TimelineEntry.id.desc()).limit(min(limit, 200))))
