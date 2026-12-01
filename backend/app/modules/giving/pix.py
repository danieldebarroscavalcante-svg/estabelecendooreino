"""Static Pix QR (BR Code, EMV standard of the Banco Central), paid straight to the church's key (ADR 0011)."""

import re
import unicodedata
from decimal import Decimal

GUI = "br.gov.bcb.pix"


def _field(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def _plain(text: str, limit: int) -> str:
    """Bank apps expect upper-case ASCII without accents in name and city."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]", "", ascii_text).strip()[:limit]


def crc16(payload: str) -> str:
    """CRC16-CCITT-FALSE (polynomial 0x1021, start 0xFFFF), as the BR Code asks."""
    crc = 0xFFFF
    for byte in payload.encode():
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def payload(*, key: str, name: str, city: str, amount: Decimal, txid: str, description: str | None = None) -> str:
    """The "copia e cola" text. The same text becomes the QR code."""
    if not re.fullmatch(r"[A-Za-z0-9]{1,25}", txid):
        raise ValueError("txid: 1 a 25 letras ou números")
    account = _field("00", GUI) + _field("01", key)
    if description:
        account += _field("02", _plain(description, 40))
    body = (
        _field("00", "01")
        + _field("26", account)
        + _field("52", "0000")
        + _field("53", "986")
        + _field("54", f"{amount:.2f}")
        + _field("58", "BR")
        + _field("59", _plain(name, 25))
        + _field("60", _plain(city, 15))
        + _field("62", _field("05", txid))
        + "6304"
    )
    return body + crc16(body)
