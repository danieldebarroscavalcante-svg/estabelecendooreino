from datetime import date, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import AppError
from app.core.time import utcnow
from app.modules.people.models import HouseholdMember, Person, PersonStatus, RegistrationReview, TimelineEntry

ADULT_AGE = 18

# Proposal from the Phase 0 answers (docs/fase-0/10-dados-iniciais.md), editable later.
DEFAULT_STATUSES = [
    # key, name, counts_as_member, allows_login
    ("visitante", "Visitante", False, True),
    ("frequentador", "Frequentador", True, True),
    ("novo_convertido", "Novo convertido", True, True),
    ("membro", "Membro", True, True),
    ("afastado", "Afastado", True, True),
    ("transferido", "Transferido", False, False),
    ("falecido", "Falecido", False, False),
]


def ensure_statuses(db: Session) -> None:
    existing = {s.key for s in db.scalars(select(PersonStatus))}
    for order, (key, name, member, login) in enumerate(DEFAULT_STATUSES):
        if key not in existing:
            db.add(PersonStatus(key=key, name=name, sort_order=order, counts_as_member=member, allows_login=login))
    db.flush()


def status_by_key(db: Session, key: str) -> PersonStatus:
    status = db.scalar(select(PersonStatus).where(PersonStatus.key == key))
    if status is None:
        raise AppError(500, "status_missing", f"Situação de cadastro '{key}' não existe. Rode o seed.")
    return status


def get_person(db: Session, person_id: int) -> Person | None:
    return db.get(Person, person_id)


def get_status(db: Session, person: Person) -> PersonStatus:
    status = db.get(PersonStatus, person.status_id)
    assert status is not None
    return status


def is_minor(person: Person, today: date | None = None) -> bool:
    if person.birth_date is None:
        return False
    today = today or date.today()
    years = today.year - person.birth_date.year - ((today.month, today.day) < (person.birth_date.month, person.birth_date.day))
    return years < ADULT_AGE


def create_person(db: Session, *, full_name: str, email: str | None, status_key: str = "visitante", birth_date: date | None = None) -> Person:
    person = Person(full_name=full_name.strip(), email=email, status_id=status_by_key(db, status_key).id, birth_date=birth_date)
    db.add(person)
    db.flush()
    return person


def single_unclaimed_by_email(db: Session, email: str) -> Person | None:
    """The only living registration with this e-mail and no account, if there is exactly one."""
    from app.modules.identity.models import UserAccount  # identity is a core module

    with_account = select(UserAccount.person_id)
    rows = db.scalars(
        select(Person).where(func.lower(Person.email) == email.lower(), Person.anonymized_at.is_(None), Person.id.not_in(with_account)).limit(2)
    ).all()
    return rows[0] if len(rows) == 1 else None


def can_sign_in(db: Session, person: Person) -> bool:
    return person.anonymized_at is None and get_status(db, person).allows_login


def anonymize(db: Session, person: Person) -> None:
    """Remove everything that identifies the person (LGPD art. 18, VI) and keep aggregate history."""
    person.full_name = "Pessoa anonimizada"
    for column in (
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
    ):
        setattr(person, column, None)
    person.custom_fields = {}
    person.anonymized_at = utcnow()
    # Family links identify the person through their relatives.
    db.execute(delete(HouseholdMember).where(HouseholdMember.person_id == person.id))
    # The history and the registration details can name the person, so they go too.
    db.execute(delete(TimelineEntry).where(TimelineEntry.person_id == person.id))
    for review in db.scalars(select(RegistrationReview).where(RegistrationReview.person_id == person.id)):
        review.details = {}
    db.flush()


def export(person: Person, status: PersonStatus) -> dict:
    return {
        "nome": person.full_name,
        "nome_social": person.social_name,
        "apelido": person.nickname,
        "nascimento": person.birth_date.isoformat() if person.birth_date else None,
        "genero": person.gender,
        "cpf": person.cpf,
        "email": person.email,
        "telefone": person.phone,
        "endereco": {
            "cep": person.cep,
            "logradouro": person.street,
            "numero": person.number,
            "complemento": person.complement,
            "bairro": person.district,
            "cidade": person.city,
            "uf": person.state,
        },
        "situacao": status.name,
        "batismo": person.baptism_date.isoformat() if person.baptism_date else None,
        "membresia": person.membership_date.isoformat() if person.membership_date else None,
        "estado_civil": person.marital_status,
        "campos_adicionais": person.custom_fields,
        "cadastrado_em": person.created_at.isoformat() if person.created_at else None,
    }


# --- data retention (LGPD, 12 months) ---------------------------------------------------------


def member_ids(db: Session) -> set[int]:
    return set(db.scalars(select(Person.id).join(PersonStatus, PersonStatus.id == Person.status_id).where(PersonStatus.counts_as_member.is_(True))))


def retention_candidates(db: Session, cutoff: datetime) -> set[int]:
    """Visitors untouched since ``cutoff``: not changed, no history entry, not pending review, not in a family with a member."""
    visitors = (
        select(Person.id)
        .join(PersonStatus, PersonStatus.id == Person.status_id)
        .where(
            PersonStatus.key == "visitante",
            Person.anonymized_at.is_(None),
            Person.deceased_at.is_(None),
            Person.merged_into_id.is_(None),
            Person.created_at < cutoff,
            Person.updated_at < cutoff,
        )
    )
    ids = set(db.scalars(visitors))
    if not ids:
        return ids
    recent = set(db.scalars(select(TimelineEntry.person_id).where(TimelineEntry.occurred_at >= cutoff, TimelineEntry.person_id.in_(ids))))
    pending = set(db.scalars(select(RegistrationReview.person_id).where(RegistrationReview.status == "pendente", RegistrationReview.person_id.in_(ids))))
    # A visitor is also kept while someone of their family is a member: the family record belongs to that member.
    own = aliased(HouseholdMember)
    kin = aliased(HouseholdMember)
    with_member = set(
        db.scalars(
            select(own.person_id)
            .join(kin, kin.household_id == own.household_id)
            .join(Person, Person.id == kin.person_id)
            .join(PersonStatus, PersonStatus.id == Person.status_id)
            .where(own.person_id.in_(ids), PersonStatus.counts_as_member.is_(True))
        )
    )
    return ids - recent - pending - with_member
