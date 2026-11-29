"""Envelope encryption for sensitive fields (ADR 0009).

Each value gets its own random data key (AES-256-GCM). The data key is wrapped with the master
key from settings. Stored format: ``v1.<key_id>.<wrapped_key_b64>.<nonce+ciphertext_b64>``.
An optional ``context`` string (for example ``"user_account.totp:42"``) is bound as associated
data, so a value copied to another row or column fails to decrypt.
"""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

VERSION = "v1"


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64d(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _master_keys() -> dict[str, bytes]:
    settings = get_settings()
    key = base64.b64decode(settings.field_encryption_key.get_secret_value())
    if len(key) != 32:
        raise ValueError("MER_FIELD_ENCRYPTION_KEY precisa ter 32 bytes em base64")
    return {settings.field_encryption_key_id: key}


def encrypt(plaintext: str, context: str = "") -> str:
    key_id = get_settings().field_encryption_key_id
    master = AESGCM(_master_keys()[key_id])
    data_key = AESGCM.generate_key(bit_length=256)
    wrap_nonce = os.urandom(12)
    wrapped = wrap_nonce + master.encrypt(wrap_nonce, data_key, key_id.encode())
    nonce = os.urandom(12)
    ciphertext = AESGCM(data_key).encrypt(nonce, plaintext.encode(), context.encode())
    return ".".join([VERSION, key_id, _b64e(wrapped), _b64e(nonce + ciphertext)])


def decrypt(token: str, context: str = "") -> str:
    version, key_id, wrapped_b64, payload_b64 = token.split(".")
    if version != VERSION:
        raise ValueError(f"Versão de criptografia desconhecida: {version}")
    master = AESGCM(_master_keys()[key_id])
    wrapped = _b64d(wrapped_b64)
    data_key = master.decrypt(wrapped[:12], wrapped[12:], key_id.encode())
    payload = _b64d(payload_b64)
    return AESGCM(data_key).decrypt(payload[:12], payload[12:], context.encode()).decode()
