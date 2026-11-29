import json
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import not_found
from app.core.time import utcnow
from app.modules.access import service as access
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.identity import service as identity
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from app.modules.privacy.models import DataSubjectRequest

public_router = APIRouter(prefix="/legal", tags=["privacidade"])
router = APIRouter(tags=["privacidade"])


class AcceptIn(BaseModel):
    document_ids: list[int]


class ConsentIn(BaseModel):
    granted: bool


class RequestIn(BaseModel):
    kind: Literal["acesso", "correcao", "exclusao"]
    details: str | None = Field(default=None, max_length=2000)


class RequestOut(BaseModel):
    id: uuid.UUID
    kind: str
    status: str
    details: str | None
    due_at: datetime
    created_at: datetime
    resolved_at: datetime | None
    person_name: str | None = None


class ResolveIn(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=2000)


def _request_out(db: Session, r: DataSubjectRequest, with_name: bool = False) -> RequestOut:
    person = people.get_person(db, r.person_id) if with_name else None
    return RequestOut(
        id=r.public_id,
        kind=r.kind,
        status=r.status,
        details=r.details,
        due_at=r.due_at,
        created_at=r.created_at,
        resolved_at=r.resolved_at,
        person_name=person.display_name if person else None,
    )


@public_router.get("")
def legal_documents(db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": d.id, "kind": d.kind, "version": d.version, "title": d.title, "published_at": d.published_at} for d in privacy.current_documents(db)]


@public_router.get("/{kind}")
def legal_document(kind: str, db: Session = Depends(get_db)) -> dict:
    doc = privacy.current_document(db, kind)
    return {"id": doc.id, "kind": doc.kind, "version": doc.version, "title": doc.title, "content_md": doc.content_md, "published_at": doc.published_at}


@router.get("/me/privacy")
def my_privacy(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write", allow_legal_pending=True))) -> dict:
    active = privacy.active_consents(db, ctx.person_id)
    requests = db.scalars(select(DataSubjectRequest).where(DataSubjectRequest.person_id == ctx.person_id).order_by(DataSubjectRequest.created_at.desc()))
    return {
        "consents": [
            {
                "purpose": p.key,
                "label": p.label,
                "description": p.description,
                "legal_basis": p.legal_basis,
                "required": p.required,
                "granted": p.key in active,
                "granted_at": active[p.key].granted_at if p.key in active else None,
            }
            for p in privacy.PURPOSES.values()
            if not p.guardian_only
        ],
        "pending_documents": [{"id": d.id, "kind": d.kind, "version": d.version, "title": d.title} for d in privacy.pending_documents(db, ctx.person_id)],
        "requests": [_request_out(db, r) for r in requests],
    }


@router.post("/me/legal/accept")
def accept(
    body: AcceptIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write", allow_legal_pending=True))
) -> dict:
    privacy.accept_documents(db, ctx.person_id, body.document_ids, ip=client_ip(request), user_agent=request.headers.get("user-agent"))
    db.commit()
    return {"pending": [d.id for d in privacy.pending_documents(db, ctx.person_id)]}


@router.put("/me/consents/{purpose}")
def set_consent(
    purpose: str,
    body: ConsentIn,
    request: Request,
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(require("self_profile.write", allow_legal_pending=True)),
) -> dict:
    privacy.set_consent(
        db,
        person_id=ctx.person_id,
        purpose=purpose,
        granted=body.granted,
        given_by_person_id=ctx.person_id,
        actor_account_id=ctx.account_id,
        ip=client_ip(request),
    )
    db.commit()
    return {"purpose": purpose, "granted": body.granted}


@router.get("/me/data-export")
def data_export(
    request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.export", allow_legal_pending=True))
) -> Response:
    person = people.get_person(db, ctx.person_id)
    assert person is not None
    data = {
        "gerado_em": utcnow().isoformat(),
        "controlador": "Ministério Estabelecendo o Reino",
        "cadastro": people.export(person, people.get_status(db, person)),
        "conta": identity.export_account(db, person.id),
        "papeis": [
            {"papel": role.name, "escopo": a.scope_type, "situacao": a.status, "desde": a.created_at.isoformat()}
            for a, role in access.list_assignments(db, ctx.account_id)
        ],
        **privacy.privacy_export(db, person.id),
    }
    audit.record(
        db, actor_account_id=ctx.account_id, action="privacy.export", entity="person", entity_id=person.id, sensitivity="privacidade", ip=client_ip(request)
    )
    db.commit()
    body = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    filename = f"meus-dados-mer-{utcnow():%Y-%m-%d}.json"
    return Response(content=body, media_type="application/json; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post("/me/data-requests", status_code=201)
def create_request(
    body: RequestIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("privacy_requests.write", allow_legal_pending=True))
) -> RequestOut:
    r = privacy.create_request(db, person_id=ctx.person_id, kind=body.kind, details=body.details, actor_account_id=ctx.account_id, ip=client_ip(request))
    db.commit()
    return _request_out(db, r)


@router.get("/privacy/requests")
def list_requests(
    status: str | None = "aberto", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("privacy_requests.read"))
) -> list[RequestOut]:
    return [_request_out(db, r, with_name=True) for r in privacy.list_requests(db, status)]


@router.post("/privacy/requests/{request_id}/resolve")
def resolve_request(
    request_id: uuid.UUID, body: ResolveIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("privacy_requests.read"))
) -> RequestOut:
    r = db.scalar(select(DataSubjectRequest).where(DataSubjectRequest.public_id == request_id))
    if r is None:
        raise not_found("Pedido não encontrado.")
    if not (ctx.has_any("privacy_requests.write") or ctx.has_any("privacy_requests.approve")):
        raise not_found("Pedido não encontrado.")
    r = privacy.resolve_request(
        db, request_id=r.id, approve=body.approve, note=body.note, actor_account_id=ctx.account_id, actor_roles=ctx.roles, ip=client_ip(request)
    )
    db.commit()
    return _request_out(db, r, with_name=True)
