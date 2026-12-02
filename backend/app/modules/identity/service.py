"""Sign-in without passwords (ADR 0004): e-mail code or magic link, Google, and TOTP for leaders."""

import json
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

import pyotp
import segno
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core import crypto, ratelimit
from app.core.config import get_settings
from app.core.email import Email, render, send_email
from app.core.errors import AppError, unauthorized
from app.core.security import decode_token, encode_token, hash_token, new_numeric_code, new_opaque_token, tokens_equal
from app.core.time import utcnow
from app.modules.access import service as access
from app.modules.audit import service as audit
from app.modules.church import service as church
from app.modules.identity.models import AuthIdentity, LoginCode, RecoveryCode, RefreshToken, UserAccount
from app.modules.outbox import service as outbox
from app.modules.people import service as people

LOGIN_EMAIL = "email.login_code"
RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
INVALID_CODE = "Código inválido ou vencido. Confira o e-mail ou peça um novo."

OutcomeKind = Literal["session", "mfa", "mfa_setup", "register"]


@dataclass
class AuthOutcome:
    kind: OutcomeKind
    account: UserAccount | None = None
    token: str | None = None
    email: str | None = None
    name: str | None = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_account(db: Session, account_id: int) -> UserAccount | None:
    return db.get(UserAccount, account_id)


def get_account_by_public_id(db: Session, public_id: uuid.UUID) -> UserAccount | None:
    return db.scalar(select(UserAccount).where(UserAccount.public_id == public_id))


def get_account_by_email(db: Session, email: str) -> UserAccount | None:
    return db.scalar(select(UserAccount).where(UserAccount.email == normalize_email(email)))


def get_account_by_person(db: Session, person_id: int) -> UserAccount | None:
    return db.scalar(select(UserAccount).where(UserAccount.person_id == person_id))


def _too_many(message: str = "Muitas tentativas. Espere alguns minutos e tente de novo.") -> AppError:
    return AppError(429, "too_many_requests", message)


# ---------------------------------------------------------------- e-mail code and magic link


def request_login(db: Session, email: str, ip: str | None) -> None:
    settings = get_settings()
    email = normalize_email(email)
    window = settings.login_window_minutes * 60
    if not ratelimit.allow(f"login-email:{email}", settings.login_requests_per_email, window):
        raise _too_many()
    if ip and not ratelimit.allow(f"login-ip:{ip}", settings.login_requests_per_ip, window):
        raise _too_many()
    now = utcnow()
    db.execute(update(LoginCode).where(LoginCode.email == email, LoginCode.consumed_at.is_(None)).values(consumed_at=now))
    code, link = new_numeric_code(), new_opaque_token()
    db.add(
        LoginCode(
            email=email,
            code_hash=hash_token(f"{email}:{code}"),
            link_hash=hash_token(link),
            expires_at=now + timedelta(minutes=settings.login_code_minutes),
            ip=ip,
        )
    )
    # The code travels encrypted through the outbox: a database reader cannot use it.
    secret = crypto.encrypt(json.dumps({"code": code, "link": link}), context=LOGIN_EMAIL)
    outbox.enqueue(db, LOGIN_EMAIL, {"to": email, "secret": secret}, priority=0)


@outbox.handler(LOGIN_EMAIL)
def _send_login_email(db: Session, payload: dict) -> None:
    settings = get_settings()
    data = json.loads(crypto.decrypt(payload["secret"], context=LOGIN_EMAIL))
    link = f"{settings.public_url}/entrar/link#{data['link']}"
    text, html = render(
        "Seu código de acesso",
        [
            f"Use este código para entrar no app do Ministério Estabelecendo o Reino. Ele vale por {settings.login_code_minutes} minutos.",
            "Se preferir, toque no botão abaixo neste mesmo aparelho.",
            "Se você não pediu este código, ignore este e-mail. Ninguém da igreja vai pedir este código.",
        ],
        highlight=data["code"],
        button=("Entrar no app", link),
    )
    send_email(Email(to=payload["to"], subject=f"{data['code']} é seu código de acesso", text=text, html=html))


def _verify_ip_limit(ip: str | None) -> None:
    if ip and not ratelimit.allow(f"verify-ip:{ip}", 30, get_settings().login_window_minutes * 60):
        raise _too_many()


def verify_code(db: Session, email: str, code: str, ip: str | None) -> AuthOutcome:
    _verify_ip_limit(ip)
    settings = get_settings()
    email = normalize_email(email)
    now = utcnow()
    row = db.scalar(
        select(LoginCode)
        .where(LoginCode.email == email, LoginCode.consumed_at.is_(None), LoginCode.expires_at > now)
        .order_by(LoginCode.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if row is None:
        raise AppError(400, "invalid_code", INVALID_CODE)
    row.attempts += 1
    if row.attempts > settings.login_code_max_attempts:
        row.consumed_at = now
        db.commit()
        raise AppError(400, "invalid_code", "Muitas tentativas com este código. Peça um novo.")
    if not tokens_equal(row.code_hash, hash_token(f"{email}:{code.strip()}")):
        db.commit()  # keep the attempt count even though the request fails
        raise AppError(400, "invalid_code", INVALID_CODE)
    row.consumed_at = now
    return complete_primary_auth(db, email, method="email_code", ip=ip)


def verify_link(db: Session, token: str, ip: str | None) -> AuthOutcome:
    _verify_ip_limit(ip)
    now = utcnow()
    row = db.scalar(select(LoginCode).where(LoginCode.link_hash == hash_token(token)).with_for_update())
    if row is None or row.consumed_at is not None or row.expires_at <= now:
        raise AppError(400, "invalid_link", "Este link já foi usado ou venceu. Peça um novo código.")
    row.consumed_at = now
    return complete_primary_auth(db, row.email, method="email_link", ip=ip)


def complete_primary_auth(
    db: Session,
    email: str,
    *,
    method: str,
    ip: str | None,
    google_sub: str | None = None,
    display_name: str | None = None,
) -> AuthOutcome:
    """After the e-mail (or Google) is proven, decide the next step."""
    email = normalize_email(email)
    account = None
    if google_sub:
        linked = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "google", AuthIdentity.subject == google_sub))
        if linked is not None:
            account = get_account(db, linked.account_id)
    account = account or get_account_by_email(db, email)
    if account is None:
        token = encode_token("register", {"email": email, "google_sub": google_sub, "name": display_name}, minutes=30)
        return AuthOutcome("register", token=token, email=email, name=display_name)

    person = people.get_person(db, account.person_id)
    if not account.is_active or person is None or not people.can_sign_in(db, person):
        raise AppError(403, "account_disabled", "Esta conta está desativada. Fale com a secretaria da igreja.")
    if google_sub and db.scalar(select(AuthIdentity.id).where(AuthIdentity.account_id == account.id, AuthIdentity.provider == "google")) is None:
        db.add(AuthIdentity(account_id=account.id, provider="google", subject=google_sub, email=email))
    account.email_verified_at = account.email_verified_at or utcnow()
    audit.record(
        db,
        actor_account_id=account.id,
        action="auth.primary",
        entity="user_account",
        entity_id=account.id,
        sensitivity="acesso",
        ip=ip,
        details={"method": method},
    )

    if access.requires_mfa(db, account.id):
        token = encode_token("mfa", {"aid": account.id}, minutes=10)
        return AuthOutcome("mfa" if account.totp_enabled_at else "mfa_setup", account=account, token=token)
    return AuthOutcome("session", account=account)


def register_account(db: Session, claims: dict, full_name: str) -> UserAccount:
    email = normalize_email(claims["email"])
    if get_account_by_email(db, email) is not None:
        raise AppError(409, "account_exists", "Já existe uma conta com este e-mail. Entre pelo código.")
    from app.modules.people import reviews  # reviews reads accounts: import here to avoid a cycle

    # Someone the secretariat already registered with this e-mail: the verified e-mail proves it is
    # them, so the account joins that record instead of creating a second one.
    person = people.single_unclaimed_by_email(db, email)
    linked = person is not None
    if person is None:
        person = people.create_person(db, full_name=full_name, email=email, status_key=church.signup_status(db))
    account = UserAccount(person_id=person.id, email=email, email_verified_at=utcnow())
    db.add(account)
    db.flush()
    reviews.enqueue(db, person, "cadastro", "app", {"linked_to_existing": True} if linked else None)
    if claims.get("google_sub"):
        db.add(AuthIdentity(account_id=account.id, provider="google", subject=claims["google_sub"], email=email))
    audit.record(db, actor_account_id=account.id, action="account.create", entity="user_account", entity_id=account.id, sensitivity="acesso")
    return account


def registration_claims(token: str | None) -> dict:
    claims = decode_token(token, "register")
    if claims is None:
        raise unauthorized("O cadastro expirou. Peça um novo código de acesso.")
    return claims


# ---------------------------------------------------------------- sessions


def issue_access_token(account: UserAccount, *, mfa_verified: bool, family_id: uuid.UUID) -> str:
    return encode_token(
        "access",
        {"sub": str(account.public_id), "aid": account.id, "mfa": mfa_verified, "sid": str(family_id)},
        minutes=get_settings().access_token_minutes,
    )


def _new_refresh(db: Session, account_id: int, family_id: uuid.UUID, mfa_verified: bool, user_agent: str | None) -> str:
    raw = new_opaque_token()
    db.add(
        RefreshToken(
            account_id=account_id,
            family_id=family_id,
            token_hash=hash_token(raw),
            mfa_verified=mfa_verified,
            expires_at=utcnow() + timedelta(days=get_settings().refresh_token_days),
            user_agent=(user_agent or "")[:255],
        )
    )
    return raw


def start_session(db: Session, account: UserAccount, *, mfa_verified: bool, user_agent: str | None, ip: str | None) -> tuple[str, str]:
    family_id = uuid.uuid4()
    refresh = _new_refresh(db, account.id, family_id, mfa_verified, user_agent)
    account.last_login_at = utcnow()
    audit.record(
        db,
        actor_account_id=account.id,
        action="auth.session",
        entity="user_account",
        entity_id=account.id,
        sensitivity="acesso",
        ip=ip,
        details={"mfa": mfa_verified},
    )
    return issue_access_token(account, mfa_verified=mfa_verified, family_id=family_id), refresh


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


def rotate_refresh(db: Session, raw: str | None, user_agent: str | None) -> tuple[str, str, UserAccount]:
    if not raw:
        raise unauthorized()
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)).with_for_update())
    if row is None:
        raise unauthorized()
    if row.revoked_at is not None:
        # A rotated token came back: someone may have copied it. End the whole session.
        _revoke_family(db, row.family_id)
        audit.record(db, actor_account_id=row.account_id, action="auth.refresh_reuse", entity="user_account", entity_id=row.account_id, sensitivity="acesso")
        db.commit()
        raise unauthorized("Sua sessão foi encerrada por segurança. Entre de novo.")
    if row.expires_at <= utcnow():
        raise unauthorized()
    account = get_account(db, row.account_id)
    if account is None or not account.is_active:
        raise unauthorized()
    row.revoked_at = utcnow()
    new_raw = _new_refresh(db, account.id, row.family_id, row.mfa_verified, user_agent)
    return issue_access_token(account, mfa_verified=row.mfa_verified, family_id=row.family_id), new_raw, account


def logout(db: Session, raw: str | None) -> None:
    if not raw:
        return
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    if row is not None:
        _revoke_family(db, row.family_id)


def revoke_all_sessions(db: Session, account_id: int) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.account_id == account_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


# ---------------------------------------------------------------- second factor (TOTP)


def mfa_account(db: Session, token: str | None) -> UserAccount:
    claims = decode_token(token, "mfa")
    account = get_account(db, claims["aid"]) if claims else None
    if account is None or not account.is_active:
        raise unauthorized("A verificação expirou. Entre de novo.")
    return account


def _totp_context(account: UserAccount) -> str:
    return f"user_account.totp:{account.id}"


def start_totp_setup(db: Session, account: UserAccount) -> dict:
    if account.totp_enabled_at is not None:
        raise AppError(409, "mfa_enabled", "A verificação em duas etapas já está ativa.")
    secret = pyotp.random_base32()
    account.totp_secret_enc = crypto.encrypt(secret, context=_totp_context(account))
    uri = pyotp.TOTP(secret).provisioning_uri(name=account.email, issuer_name="MER")
    qr = segno.make(uri, error="m").svg_data_uri(scale=6, dark="#1D1D1F", border=2)
    return {"secret": secret, "otpauth_uri": uri, "qr_svg": qr}


def _check_totp(account: UserAccount, code: str) -> bool:
    if not account.totp_secret_enc:
        return False
    secret = crypto.decrypt(account.totp_secret_enc, context=_totp_context(account))
    if not pyotp.TOTP(secret).verify(code, valid_window=1):
        return False
    # A code works once, even inside its 30-second window.
    return ratelimit.hit(f"totp-used:{account.id}:{code}", 120) == 1


def _new_recovery_codes(db: Session, account: UserAccount) -> list[str]:
    db.execute(delete(RecoveryCode).where(RecoveryCode.account_id == account.id))
    codes = []
    for _ in range(10):
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(8))
        codes.append(f"{raw[:4]}-{raw[4:]}")
        db.add(RecoveryCode(account_id=account.id, code_hash=hash_token(f"recovery:{account.id}:{raw}")))
    return codes


def confirm_totp_setup(db: Session, account: UserAccount, code: str, ip: str | None) -> list[str]:
    if account.totp_enabled_at is not None or not account.totp_secret_enc:
        raise AppError(409, "mfa_setup_missing", "Comece a configuração de novo.")
    if not _check_totp(account, code.strip()):
        raise AppError(400, "invalid_code", "Código incorreto. Confira o horário do celular e tente de novo.")
    account.totp_enabled_at = utcnow()
    audit.record(db, actor_account_id=account.id, action="mfa.enable", entity="user_account", entity_id=account.id, sensitivity="acesso", ip=ip)
    return _new_recovery_codes(db, account)


def verify_second_factor(db: Session, account: UserAccount, code: str, ip: str | None) -> None:
    if not ratelimit.allow(f"mfa:{account.id}", 10, 15 * 60):
        raise _too_many()
    cleaned = code.replace("-", "").replace(" ", "").upper()
    if cleaned.isdigit() and len(cleaned) == 6:
        if _check_totp(account, cleaned):
            return
    else:
        row = db.scalar(
            select(RecoveryCode).where(
                RecoveryCode.account_id == account.id,
                RecoveryCode.used_at.is_(None),
                RecoveryCode.code_hash == hash_token(f"recovery:{account.id}:{cleaned}"),
            )
        )
        if row is not None:
            row.used_at = utcnow()
            audit.record(db, actor_account_id=account.id, action="mfa.recovery_used", entity="user_account", entity_id=account.id, sensitivity="acesso", ip=ip)
            return
    raise AppError(400, "invalid_code", "Código incorreto.")


def remaining_recovery_codes(db: Session, account_id: int) -> int:
    return len(db.scalars(select(RecoveryCode.id).where(RecoveryCode.account_id == account_id, RecoveryCode.used_at.is_(None))).all())


# ---------------------------------------------------------------- LGPD support


def deactivate_person_account(db: Session, person_id: int) -> None:
    account = get_account_by_person(db, person_id)
    if account is None:
        return
    revoke_all_sessions(db, account.id)
    db.execute(delete(AuthIdentity).where(AuthIdentity.account_id == account.id))
    db.execute(delete(RecoveryCode).where(RecoveryCode.account_id == account.id))
    account.is_active = False
    account.totp_secret_enc = None
    account.email = f"removido-{account.public_id}@anonimizado.invalid"


def export_account(db: Session, person_id: int) -> dict | None:
    account = get_account_by_person(db, person_id)
    if account is None:
        return None
    providers = db.scalars(select(AuthIdentity.provider).where(AuthIdentity.account_id == account.id)).all()
    return {
        "email": account.email,
        "criada_em": account.created_at.isoformat(),
        "ultimo_acesso": account.last_login_at.isoformat() if account.last_login_at else None,
        "login_externo": list(providers),
        "verificacao_em_duas_etapas": account.totp_enabled_at is not None,
    }


# --- data retention (LGPD, 12 months) ---------------------------------------------------------


def person_ids_with_account(db: Session) -> set[int]:
    return set(db.scalars(select(UserAccount.person_id)))
