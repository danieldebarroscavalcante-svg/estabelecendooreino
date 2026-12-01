"""Signed tokens of events, compatible with EVENTMER (same formats and the same secret on migration day)."""

import hashlib
import hmac

from app.core.config import get_settings
from app.core.security import decode_token, encode_token

RECEPTION_HOURS = 14


def _secret() -> bytes:
    settings = get_settings()
    configured = settings.events_qr_secret.get_secret_value()
    if configured:
        return configured.encode()
    return hashlib.sha256(b"events-qr:" + settings.jwt_secret.get_secret_value().encode()).hexdigest().encode()


def _mac(message: str, length: int) -> str:
    return hmac.new(_secret(), message.encode(), hashlib.sha256).hexdigest()[:length]


def sign_qr(ticket_public_id: str) -> str:
    """QR content: public id plus a truncated HMAC. No personal data."""
    return f"EVM1.{ticket_public_id}.{_mac(ticket_public_id, 16)}"


def verify_qr(content: str) -> str | None:
    parts = content.strip().split(".")
    if len(parts) != 3 or parts[0] != "EVM1":
        return None
    return parts[1] if hmac.compare_digest(sign_qr(parts[1]), content.strip()) else None


def _signed(prefix: str, public_id: str) -> str:
    return f"{public_id}.{_mac(f'{prefix}:{public_id}', 24)}"


def _verified(prefix: str, token: str | None) -> str | None:
    public_id, _, _ = (token or "").partition(".")
    if not public_id:
        return None
    return public_id if hmac.compare_digest(_signed(prefix, public_id), token or "") else None


def sign_order_token(order_public_id: str) -> str:
    """The "my tickets" link sent by e-mail (no sign-in)."""
    return _signed("order", order_public_id)


def verify_order_token(token: str | None) -> str | None:
    return _verified("order", token)


def sign_waitlist_token(entry_public_id: str) -> str:
    """The personal link of whoever was called from the waiting list."""
    return _signed("wait", entry_public_id)


def verify_waitlist_token(token: str | None) -> str | None:
    return _verified("wait", token)


def code_fingerprint(code: str) -> str:
    return hashlib.sha256(f"checkin:{code}".encode()).hexdigest()[:12]


def reception_token(event_id: int, name: str, code: str) -> str:
    """A reception volunteer's access: check-in of one event only, until the code changes."""
    return encode_token("event_reception", {"event": event_id, "name": name, "cv": code_fingerprint(code)}, RECEPTION_HOURS * 60)


def read_reception_token(token: str | None) -> dict | None:
    return decode_token(token, "event_reception")
