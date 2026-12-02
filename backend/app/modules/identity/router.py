from urllib.parse import quote

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError, not_found
from app.core.security import decode_token, encode_token, new_opaque_token
from app.modules.access.deps import ACCESS_COOKIE, client_ip, get_access
from app.modules.access.service import AccessContext
from app.modules.identity import google
from app.modules.identity import service as identity
from app.modules.identity.schemas import AuthStep, CodeRequest, CodeVerify, LinkVerify, Me, MfaCode, MfaSetup, RecoveryCodes, Registration
from app.modules.outbox import service as outbox
from app.modules.people import service as people
from app.modules.privacy import service as privacy

router = APIRouter(prefix="/auth", tags=["login"])
me_router = APIRouter(tags=["perfil"])

REFRESH_COOKIE = "mer_rt"
MFA_COOKIE = "mer_mfa"
REGISTER_COOKIE = "mer_reg"
OAUTH_COOKIE = "mer_oauth"
AUTH_PATH = "/api/v1/auth"


def _cookie(response: Response, name: str, value: str, *, max_age: int, path: str) -> None:
    response.set_cookie(name, value, max_age=max_age, path=path, httponly=True, secure=get_settings().cookie_secure, samesite="lax")


def _clear(response: Response, name: str, path: str) -> None:
    response.delete_cookie(name, path=path, httponly=True, secure=get_settings().cookie_secure, samesite="lax")


def _set_session(response: Response, access_token: str, refresh: str) -> None:
    settings = get_settings()
    _cookie(response, ACCESS_COOKIE, access_token, max_age=settings.access_token_minutes * 60, path="/")
    _cookie(response, REFRESH_COOKIE, refresh, max_age=settings.refresh_token_days * 86400, path=AUTH_PATH)
    _clear(response, MFA_COOKIE, AUTH_PATH)
    _clear(response, REGISTER_COOKIE, AUTH_PATH)


def _apply(db: Session, request: Request, response: Response, outcome: identity.AuthOutcome) -> AuthStep:
    if outcome.kind == "session":
        assert outcome.account is not None
        access_token, refresh = identity.start_session(
            db, outcome.account, mfa_verified=False, user_agent=request.headers.get("user-agent"), ip=client_ip(request)
        )
        _set_session(response, access_token, refresh)
    elif outcome.kind in ("mfa", "mfa_setup"):
        assert outcome.token is not None
        _cookie(response, MFA_COOKIE, outcome.token, max_age=600, path=AUTH_PATH)
    else:
        assert outcome.token is not None
        _cookie(response, REGISTER_COOKIE, outcome.token, max_age=1800, path=AUTH_PATH)
    return AuthStep(next=outcome.kind, email=outcome.email, name=outcome.name)


@router.post("/code/request", status_code=202)
def request_code(body: CodeRequest, request: Request, db: Session = Depends(get_db)) -> dict:
    identity.request_login(db, body.email, client_ip(request))
    outbox.commit(db)
    return {"message": "Enviamos um código para o seu e-mail. Ele vale por 10 minutos."}


@router.post("/code/verify")
def verify_code(body: CodeVerify, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthStep:
    step = _apply(db, request, response, identity.verify_code(db, body.email, body.code, client_ip(request)))
    db.commit()
    return step


@router.post("/link/verify")
def verify_link(body: LinkVerify, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthStep:
    step = _apply(db, request, response, identity.verify_link(db, body.token, client_ip(request)))
    db.commit()
    return step


@router.get("/google/start")
def google_start(next_path: str = "/app") -> RedirectResponse:
    if not get_settings().google_enabled:
        raise not_found("Login com Google não está configurado.")
    state, nonce, verifier = new_opaque_token(), new_opaque_token(), new_opaque_token(48)
    response = RedirectResponse(google.authorization_url(state=state, nonce=nonce, verifier=verifier), status_code=302)
    safe_next = next_path if next_path.startswith("/") and not next_path.startswith("//") else "/app"
    oauth = encode_token("oauth", {"state": state, "nonce": nonce, "verifier": verifier, "next": safe_next}, minutes=10)
    _cookie(response, OAUTH_COOKIE, oauth, max_age=600, path=f"{AUTH_PATH}/google")
    return response


@router.get("/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", db: Session = Depends(get_db)) -> RedirectResponse:
    oauth = decode_token(request.cookies.get(OAUTH_COOKIE), "oauth")
    if oauth is None or not state or state != oauth["state"] or not code:
        return RedirectResponse("/entrar?erro=google", status_code=302)
    claims = google.verify_id_token(google.exchange_code(code, oauth["verifier"]), oauth["nonce"])
    outcome = identity.complete_primary_auth(
        db, claims["email"], method="google", ip=client_ip(request), google_sub=claims["sub"], display_name=claims.get("name")
    )
    next_q = f"next={quote(oauth['next'])}"
    target = {
        "session": oauth["next"],
        "mfa": f"/entrar/verificacao?{next_q}",
        "mfa_setup": f"/entrar/verificacao?modo=configurar&{next_q}",
        "register": f"/entrar/cadastro?{next_q}",
    }[outcome.kind]
    response = RedirectResponse(target, status_code=302)
    _apply(db, request, response, outcome)
    _clear(response, OAUTH_COOKIE, f"{AUTH_PATH}/google")
    db.commit()
    return response


@router.get("/register")
def registration_info(request: Request, db: Session = Depends(get_db)) -> dict:
    claims = identity.registration_claims(request.cookies.get(REGISTER_COOKIE))
    documents = [{"id": d.id, "kind": d.kind, "version": d.version, "title": d.title} for d in privacy.current_documents(db)]
    purposes = [
        {"key": p.key, "label": p.label, "description": p.description, "legal_basis": p.legal_basis, "required": p.required}
        for p in privacy.PURPOSES.values()
        if not p.guardian_only
    ]
    return {"email": claims["email"], "name": claims.get("name"), "documents": documents, "purposes": purposes}


@router.post("/register")
def register(body: Registration, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthStep:
    claims = identity.registration_claims(request.cookies.get(REGISTER_COOKIE))
    if not body.adult:
        raise AppError(
            400,
            "adult_required",
            "Para ter conta própria é preciso ter 18 anos ou mais. Se você é menor, peça a um dos seus pais para cadastrar você na família.",
        )
    privacy.validate_signup(db, document_ids=body.document_ids, consents=body.consents)
    account = identity.register_account(db, claims, body.full_name)
    privacy.record_signup(
        db,
        person_id=account.person_id,
        document_ids=body.document_ids,
        consents=body.consents,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    step = _apply(db, request, response, identity.AuthOutcome("session", account=account))
    db.commit()
    return step


@router.post("/mfa/setup/start")
def mfa_setup_start(request: Request, db: Session = Depends(get_db)) -> MfaSetup:
    account = identity.mfa_account(db, request.cookies.get(MFA_COOKIE))
    setup = identity.start_totp_setup(db, account)
    db.commit()
    return MfaSetup(**setup)


@router.post("/mfa/setup/confirm")
def mfa_setup_confirm(body: MfaCode, request: Request, response: Response, db: Session = Depends(get_db)) -> RecoveryCodes:
    account = identity.mfa_account(db, request.cookies.get(MFA_COOKIE))
    codes = identity.confirm_totp_setup(db, account, body.code, client_ip(request))
    access_token, refresh = identity.start_session(db, account, mfa_verified=True, user_agent=request.headers.get("user-agent"), ip=client_ip(request))
    _set_session(response, access_token, refresh)
    db.commit()
    return RecoveryCodes(recovery_codes=codes)


@router.post("/mfa/verify")
def mfa_verify(body: MfaCode, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthStep:
    account = identity.mfa_account(db, request.cookies.get(MFA_COOKIE))
    if account.totp_enabled_at is None:
        raise AppError(409, "mfa_setup_required", "Configure a verificação em duas etapas primeiro.")
    try:
        identity.verify_second_factor(db, account, body.code, client_ip(request))
    finally:
        db.commit()  # keep a used recovery code marked even if something fails later
    access_token, refresh = identity.start_session(db, account, mfa_verified=True, user_agent=request.headers.get("user-agent"), ip=client_ip(request))
    _set_session(response, access_token, refresh)
    db.commit()
    return AuthStep(next="session")


@router.post("/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    access_token, new_refresh, _ = identity.rotate_refresh(db, request.cookies.get(REFRESH_COOKIE), request.headers.get("user-agent"))
    settings = get_settings()
    _cookie(response, ACCESS_COOKIE, access_token, max_age=settings.access_token_minutes * 60, path="/")
    _cookie(response, REFRESH_COOKIE, new_refresh, max_age=settings.refresh_token_days * 86400, path=AUTH_PATH)
    db.commit()
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    identity.logout(db, request.cookies.get(REFRESH_COOKIE))
    db.commit()
    _clear(response, ACCESS_COOKIE, "/")
    _clear(response, REFRESH_COOKIE, AUTH_PATH)
    return {"ok": True}


@me_router.get("/me")
def me(ctx: AccessContext = Depends(get_access), db: Session = Depends(get_db)) -> Me:
    account = identity.get_account(db, ctx.account_id)
    person = people.get_person(db, ctx.person_id)
    assert account is not None and person is not None
    return Me(
        account_id=str(account.public_id),
        email=account.email,
        name=person.display_name,
        status=people.get_status(db, person).name,
        roles=ctx.roles,
        roles_waiting_mfa=ctx.roles_waiting_mfa,
        permissions=ctx.permissions_summary(),
        mfa_enabled=account.totp_enabled_at is not None,
        mfa_verified=ctx.mfa_verified,
        recovery_codes_left=identity.remaining_recovery_codes(db, account.id),
        legal_pending=[d.id for d in privacy.pending_documents(db, person.id)],
        consents_missing=privacy.missing_required_consents(db, person.id),
    )
