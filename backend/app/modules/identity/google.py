"""Sign in with Google (OpenID Connect, authorization code with PKCE)."""

import base64
import hashlib
from functools import lru_cache
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import get_settings
from app.core.errors import AppError

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - an endpoint, not a secret
JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


def redirect_uri() -> str:
    return f"{get_settings().public_url}/api/v1/auth/google/callback"


def code_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def authorization_url(*, state: str, nonce: str, verifier: str) -> str:
    params = {
        "client_id": get_settings().google_client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge(verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def exchange_code(code: str, verifier: str) -> str:
    """Return the ID token for an authorization code."""
    settings = get_settings()
    response = httpx.post(
        TOKEN_URL,
        data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "redirect_uri": redirect_uri(),
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
        timeout=10,
    )
    if response.status_code != 200:
        raise AppError(400, "google_failed", "O Google não confirmou o login. Tente de novo.")
    return response.json()["id_token"]


@lru_cache
def _jwks() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(JWKS_URL, cache_keys=True)


def verify_id_token(id_token: str, nonce: str) -> dict:
    signing_key = _jwks().get_signing_key_from_jwt(id_token)
    claims = jwt.decode(id_token, signing_key.key, algorithms=["RS256"], audience=get_settings().google_client_id, issuer=ISSUERS)
    if claims.get("nonce") != nonce:
        raise AppError(400, "google_failed", "O login com Google não pôde ser confirmado.")
    if not claims.get("email_verified"):
        raise AppError(400, "google_unverified", "Seu e-mail no Google não está verificado. Entre pelo código por e-mail.")
    return claims
