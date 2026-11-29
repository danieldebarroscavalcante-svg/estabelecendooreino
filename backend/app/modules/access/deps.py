from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db, set_request_identity
from app.core.errors import AppError, forbidden, unauthorized
from app.core.security import decode_token
from app.modules.access.catalog import grants_for
from app.modules.access.service import AccessContext, build_context
from app.modules.identity import service as identity
from app.modules.people import service as people
from app.modules.privacy import service as privacy

ACCESS_COOKIE = "mer_at"


def client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def _token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:]
    return request.cookies.get(ACCESS_COOKIE)


def get_access(request: Request, db: Session = Depends(get_db)) -> AccessContext:
    claims = decode_token(_token(request), "access")
    if claims is None:
        raise unauthorized()
    account = identity.get_account(db, claims["aid"])
    if account is None or not account.is_active:
        raise unauthorized()
    person = people.get_person(db, account.person_id)
    if person is None or not people.can_sign_in(db, person):
        raise unauthorized()
    status = people.get_status(db, person)
    ctx = build_context(
        db,
        account_id=account.id,
        person_id=person.id,
        is_member=status.counts_as_member,
        mfa_verified=bool(claims.get("mfa")),
        legal_pending=bool(privacy.pending_documents(db, person.id) or privacy.missing_required_consents(db, person.id)),
    )
    # Full pastoral content only for pastors: note 2 limits leaders to "a contact happened".
    set_request_identity(db, account.id, pastoral=ctx.unrestricted("pastoral_care.read"))
    request.state.access = ctx
    return ctx


def require(permission: str, *, allow_legal_pending: bool = False) -> Callable[..., AccessContext]:
    """Dependency: the caller has ``permission`` at some reach. Endpoints still check the scope."""

    def dependency(ctx: AccessContext = Depends(get_access)) -> AccessContext:
        if ctx.legal_pending and not allow_legal_pending:
            raise AppError(428, "legal_pending", "Leia e aceite os termos para continuar.")
        if not ctx.has_any(permission):
            if any(g.permission == permission for role in ctx.roles_waiting_mfa for g in grants_for(role)):
                raise AppError(403, "mfa_required", "Entre de novo com a verificação em duas etapas para usar esta função.")
            raise forbidden()
        return ctx

    return dependency
