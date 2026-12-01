"""Registrations the secretariat confirms: self sign-ups, visitor cards and possible duplicates (F1-10, F1-12).

People register themselves during the signup campaign. Every new record goes to a queue; when its
e-mail or phone matches another person, it goes as a possible duplicate, and the secretariat
either confirms it as a different person or joins the two registrations into one.
"""

from dataclasses import dataclass

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.core.time import utcnow
from app.modules.identity.models import UserAccount
from app.modules.people import records
from app.modules.people import service as base
from app.modules.people.models import HouseholdMember, Person, PersonStatus, RegistrationReview, TimelineEntry

KINDS = {"cadastro": "Cadastro novo", "visitante": "Visitante", "duplicado": "Possível cadastro repetido"}
SOURCES = {
    "app": "Entrou no app",
    "familia": "Cadastrado pela família",
    "perfil": "Atualizou os próprios dados",
    "visitante_site": "Formulário do site",
    "visitante_qr": "QR no culto",
    "mer_home": "Pedido pelo mapa do MER HOME",
    "mer_home_relatorio": "Visitante no relatório do MER HOME",
    "evento": "Inscrição em evento",
}
# Columns copied from the record that goes away into the one that stays, when the latter is empty.
FILLABLE = (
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
    "baptism_date",
    "membership_date",
)


def duplicates_of(db: Session, person: Person) -> list[Person]:
    """Other living registrations with the same e-mail or phone."""
    conditions = []
    if person.email:
        conditions.append(func.lower(Person.email) == person.email.lower())
    if person.phone:
        conditions.append(Person.phone == person.phone)
    if not conditions:
        return []
    stmt = select(Person).where(or_(*conditions), Person.id != person.id, Person.anonymized_at.is_(None)).order_by(Person.id)
    return list(db.scalars(stmt))


def enqueue(db: Session, person: Person, kind: str, source: str, details: dict | None = None) -> RegistrationReview | None:
    """Put a registration in the queue. A match by e-mail or phone turns it into a possible duplicate.

    Returns None when the person already waits in the queue for the same reason.
    """
    matches = duplicates_of(db, person)
    if matches:
        kind = "duplicado"
    pending = db.scalars(select(RegistrationReview).where(RegistrationReview.person_id == person.id, RegistrationReview.status == "pendente")).all()
    matched_id = matches[0].id if matches else None
    if any(r.kind == kind and r.matched_person_id == matched_id for r in pending):
        return None
    info = dict(details or {})
    if len(matches) > 1:
        info["other_matches"] = [m.id for m in matches[1:]]
    review = RegistrationReview(person_id=person.id, kind=kind, source=source, matched_person_id=matched_id, details=info)
    db.add(review)
    db.flush()
    return review


def recheck_duplicates(db: Session, person: Person, source: str = "perfil") -> RegistrationReview | None:
    """After a change of e-mail or phone: queue the person only if it now matches someone."""
    if not duplicates_of(db, person):
        return None
    return enqueue(db, person, "duplicado", source)


def pending_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(RegistrationReview).where(RegistrationReview.status == "pendente")) or 0


@dataclass
class ReviewRow:
    review: RegistrationReview
    person: Person
    status: PersonStatus
    matched: Person | None
    matched_status: PersonStatus | None


def list_reviews(db: Session, status: str = "pendente", limit: int = 100) -> list[ReviewRow]:
    stmt = select(RegistrationReview).where(RegistrationReview.status == status).order_by(RegistrationReview.created_at.desc(), RegistrationReview.id.desc())
    rows = []
    for review in db.scalars(stmt.limit(min(limit, 500))):
        person = db.get(Person, review.person_id)
        matched = db.get(Person, review.matched_person_id) if review.matched_person_id else None
        assert person is not None
        rows.append(ReviewRow(review, person, base.get_status(db, person), matched, base.get_status(db, matched) if matched else None))
    return rows


def get_review(db: Session, review_id: int) -> RegistrationReview:
    review = db.get(RegistrationReview, review_id)
    if review is None:
        raise not_found("Cadastro não encontrado na fila.")
    if review.status != "pendente":
        raise conflict("already_resolved", "Esse cadastro já foi resolvido.")
    return review


def _close(review: RegistrationReview, status: str, actor_account_id: int | None) -> None:
    review.status = status
    review.resolved_by_account_id = actor_account_id
    review.resolved_at = utcnow()


def confirm(db: Session, review: RegistrationReview, status_key: str | None, actor_account_id: int | None) -> Person:
    """The registration is a real, distinct person. Optionally sets the status (visitante, membro...)."""
    person = db.get(Person, review.person_id)
    assert person is not None
    if person.anonymized_at is not None:
        raise conflict("person_gone", "Esse cadastro não existe mais.")
    if status_key:
        records.apply_changes(db, person, {"status_key": status_key}, allowed={"status_key"}, actor_account_id=actor_account_id)
    _close(review, "confirmado", actor_account_id)
    db.flush()
    return person


def discard(db: Session, review: RegistrationReview, actor_account_id: int | None) -> None:
    """Spam or a test card. A record without an account is anonymized; one with an account just leaves the queue."""
    person = db.get(Person, review.person_id)
    assert person is not None
    if person.anonymized_at is None and not records.has_account(db, person.id):
        base.anonymize(db, person)
    _close(review, "descartado", actor_account_id)
    db.flush()


def merge(db: Session, review: RegistrationReview, keep: str, actor_account_id: int | None) -> Person:
    """Join a possible duplicate into one registration. ``keep`` says which one stays: "existing" or "new"."""
    if review.matched_person_id is None:
        raise bad_request("nothing_to_merge", "Esse cadastro não tem um cadastro parecido para juntar.")
    new = db.get(Person, review.person_id)
    existing = db.get(Person, review.matched_person_id)
    assert new is not None and existing is not None
    target, source = (existing, new) if keep == "existing" else (new, existing)
    merge_people(db, source, target, actor_account_id=actor_account_id)
    _close(review, "juntado", actor_account_id)
    for other in db.scalars(select(RegistrationReview).where(RegistrationReview.status == "pendente", RegistrationReview.person_id == source.id)):
        _close(other, "juntado", actor_account_id)
    db.flush()
    return target


def merge_people(db: Session, source: Person, target: Person, *, actor_account_id: int | None) -> None:
    """Move everything of ``source`` into ``target`` and anonymize ``source``."""
    from app.modules.privacy import service as privacy  # privacy imports people at module level

    if source.id == target.id:
        raise bad_request("same_person", "É o mesmo cadastro.")
    if source.anonymized_at is not None or target.anonymized_at is not None:
        raise conflict("person_gone", "Um dos cadastros não existe mais.")
    source_account = db.scalar(select(UserAccount).where(UserAccount.person_id == source.id))
    target_account = db.scalar(select(UserAccount).where(UserAccount.person_id == target.id))
    if source_account and target_account:
        raise bad_request("two_accounts", "As duas pessoas usam o app com e-mails diferentes. Peça para uma delas pedir a exclusão da conta que não usa.")

    taken_cpf = source.cpf
    source.cpf = None  # unique: free it before copying
    db.flush()
    for column in FILLABLE:
        value = taken_cpf if column == "cpf" else getattr(source, column)
        if getattr(target, column) in (None, "") and value not in (None, ""):
            setattr(target, column, value)
    target.custom_fields = {**(source.custom_fields or {}), **(target.custom_fields or {})}

    if source_account:
        source_account.person_id = target.id
        if target.email is None:
            target.email = source_account.email
    target_households = set(db.scalars(select(HouseholdMember.household_id).where(HouseholdMember.person_id == target.id)))
    for member in db.scalars(select(HouseholdMember).where(HouseholdMember.person_id == source.id)).all():
        if member.household_id in target_households:
            db.delete(member)
        else:
            member.person_id = target.id
    db.flush()
    for entry in db.scalars(select(TimelineEntry).where(TimelineEntry.person_id == source.id)):
        entry.person_id = target.id
    for review in db.scalars(select(RegistrationReview).where(RegistrationReview.matched_person_id == source.id)):
        review.matched_person_id = target.id
    privacy.reassign_person(db, source.id, target.id)
    db.execute(delete(HouseholdMember).where(HouseholdMember.person_id == source.id))
    source.merged_into_id = target.id
    base.anonymize(db, source)
    records.add_timeline(db, target.id, "cadastro", "Cadastro repetido juntado a este", actor_account_id=actor_account_id)
    db.flush()


def create_visitor(db: Session, *, full_name: str, phone: str, email: str | None, source: str, title: str, details: dict, ip: str | None) -> Person:
    """A visitor who leaves the contact without an account (site, QR, MER HOME map): a person with the
    status Visitante, the contact consent and a card in the registration queue."""
    from app.core import br
    from app.modules.privacy import service as privacy  # privacy imports people at module level

    normalized = br.normalize_phone(phone)
    if normalized is None:
        raise bad_request("invalid_phone", "Telefone inválido. Use DDD e número, como (11) 91234-5678.")
    data = {"full_name": full_name, "phone": normalized, "email": email, "status_key": "visitante"}
    person = records.create(db, data, allowed=records.STAFF_FIELDS, actor_account_id=None, title=title)
    privacy.set_consent(db, person_id=person.id, purpose="contato", granted=True, given_by_person_id=person.id, actor_account_id=None, ip=ip)
    enqueue(db, person, "visitante", source, {k: v for k, v in details.items() if v})
    return person
