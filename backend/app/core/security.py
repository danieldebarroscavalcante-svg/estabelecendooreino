import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Any

import jwt

from app.core.config import get_settings
from app.core.time import utcnow

ALGORITHM = "HS256"


def hash_token(value: str) -> str:
    """Keyed hash for anything stored to be compared later (codes, links, refresh tokens)."""
    pepper = get_settings().token_pepper.get_secret_value().encode()
    return hmac.new(pepper, value.encode(), hashlib.sha256).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


def new_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def new_numeric_code(digits: int = 6) -> str:
    return f"{secrets.randbelow(10**digits):0{digits}d}"


def encode_token(purpose: str, claims: dict[str, Any], minutes: int) -> str:
    now = utcnow()
    payload = {**claims, "typ": purpose, "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, get_settings().jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def decode_token(token: str | None, purpose: str) -> dict[str, Any] | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, get_settings().jwt_secret.get_secret_value(), algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    return payload if payload.get("typ") == purpose else None
