from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.church.models import Church, Site

# Answers of Phase 0 (docs/fase-0/10-dados-iniciais.md).
CHURCH_SEED = {
    "name": "Ministério Estabelecendo o Reino",
    "short_name": "MER",
    "cnpj": "32075447000116",
    "privacy_contact_email": "privacidade@estabelecendooreino.com",
    "youtube_url": "https://www.youtube.com/@EstabelecendooReino",
    "settings": {"cell_label": "MER HOME", "signup_status": "visitante"},
}
SITE_SEED = {
    "name": "Sede",
    "street": "Rua Clarinia",
    "number": "35",
    "district": "Guaianases",
    "city": "São Paulo",
    "state": "SP",
    "cep": "08460010",
    "is_primary": True,
}


def get_church(db: Session) -> Church | None:
    return db.scalar(select(Church).limit(1))


def primary_site(db: Session) -> Site | None:
    return db.scalar(select(Site).where(Site.is_primary.is_(True)).limit(1))


def ensure_church(db: Session) -> Church:
    church = get_church(db)
    if church is None:
        church = Church(**CHURCH_SEED)
        db.add(church)
    if primary_site(db) is None:
        db.add(Site(**SITE_SEED))
    db.flush()
    return church


def set_dpo(db: Session, person_id: int) -> None:
    church = get_church(db)
    assert church is not None
    church.dpo_person_id = person_id


def signup_status(db: Session) -> str:
    church = get_church(db)
    return (church.settings or {}).get("signup_status", "visitante") if church else "visitante"
