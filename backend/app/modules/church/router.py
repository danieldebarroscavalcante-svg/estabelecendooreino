from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import not_found
from app.modules.church import service as church
from app.modules.people import service as people

router = APIRouter(prefix="/church", tags=["igreja"])


@router.get("")
def public_info(db: Session = Depends(get_db)) -> dict:
    """Public data shown on the site, the login screen and the privacy policy."""
    info = church.get_church(db)
    if info is None:
        raise not_found("Igreja ainda não configurada. Rode o seed.")
    site = church.primary_site(db)
    dpo = people.get_person(db, info.dpo_person_id) if info.dpo_person_id else None
    return {
        "name": info.name,
        "short_name": info.short_name,
        "cell_label": (info.settings or {}).get("cell_label", "célula"),
        "youtube_url": info.youtube_url,
        "privacy_contact_email": info.privacy_contact_email,
        "dpo_name": dpo.display_name if dpo else None,
        "site": None
        if site is None
        else {
            "name": site.name,
            "address": f"{site.street}, {site.number}, {site.district}, {site.city}, {site.state}",
            "cep": site.cep,
        },
    }
