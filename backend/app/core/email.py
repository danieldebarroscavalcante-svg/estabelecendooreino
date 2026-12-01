"""E-mail senders (ADR 0010). The rest of the system only knows ``send_email``."""

import logging
import smtplib
import ssl
from collections.abc import Callable
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import make_msgid
from html import escape
from typing import Protocol

from app.core import ratelimit
from app.core.config import get_settings
from app.core.time import local_tz, utcnow

log = logging.getLogger(__name__)

# Login codes and tickets may use the whole cap; bulk sends stop earlier, leaving room for them.
TRANSACTIONAL_RESERVE = 200


@dataclass
class Attachment:
    """A file sent with the e-mail. With ``cid`` it is an inline image the HTML shows as ``cid:<cid>``."""

    filename: str
    data: bytes
    content_type: str
    cid: str | None = None


@dataclass
class Email:
    to: str
    subject: str
    text: str
    html: str
    bulk: bool = False
    headers: dict[str, str] = field(default_factory=dict)
    attachments: list[Attachment] = field(default_factory=list)


class EmailCapReached(Exception):
    pass


class Sender(Protocol):
    def send(self, email: Email) -> None: ...


class ConsoleSender:
    def send(self, email: Email) -> None:
        log.info("e-mail (console)", extra={"data": {"to": email.to, "subject": email.subject}})
        print(f"\n--- e-mail para {email.to}: {email.subject}\n{email.text}\n---")


class MemorySender:
    """Keeps messages in memory; used by the test suite."""

    def __init__(self) -> None:
        self.sent: list[Email] = []

    def send(self, email: Email) -> None:
        self.sent.append(email)


class SmtpSender:
    def send(self, email: Email) -> None:
        settings = get_settings()
        msg = EmailMessage()
        msg["From"] = settings.email_from
        msg["To"] = email.to
        msg["Reply-To"] = settings.email_reply_to
        msg["Subject"] = email.subject
        msg["Message-ID"] = make_msgid(domain=settings.email_from.rsplit("@", 1)[-1].rstrip(">"))
        for name, value in email.headers.items():
            msg[name] = value
        msg.set_content(email.text)
        msg.add_alternative(email.html, subtype="html")
        html_part = msg.get_payload()[-1]
        for attachment in email.attachments:
            maintype, subtype = attachment.content_type.split("/", 1)
            if attachment.cid:
                html_part.add_related(attachment.data, maintype=maintype, subtype=subtype, cid=f"<{attachment.cid}>", filename=attachment.filename)
            else:
                msg.add_attachment(attachment.data, maintype=maintype, subtype=subtype, filename=attachment.filename)
        password = settings.smtp_password.get_secret_value()
        if settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ssl.create_default_context(), timeout=20) as smtp:
                smtp.login(settings.smtp_username, password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(settings.smtp_username, password)
                smtp.send_message(msg)


memory_sender = MemorySender()

# Addresses that came back (bounces). The notifications module plugs its check here, so bulk e-mail skips them.
_suppressed: Callable[[str], bool] | None = None


def set_suppression_check(check: Callable[[str], bool] | None) -> None:
    global _suppressed
    _suppressed = check


def _sender() -> Sender:
    backend = get_settings().email_backend
    if backend == "memory":
        return memory_sender
    if backend == "smtp":
        return SmtpSender()
    return ConsoleSender()


def send_email(email: Email) -> bool:
    """Send one message, respecting the homologation allowlist and the daily cap.

    Returns False when the message was intentionally dropped (allowlist).
    Raises EmailCapReached when the cap is hit, so the caller can retry later.
    """
    settings = get_settings()
    allowlist = settings.allowlist
    if allowlist and email.to.lower() not in allowlist:
        log.info("e-mail descartado fora da lista de teste", extra={"data": {"subject": email.subject}})
        return False
    if email.bulk and _suppressed is not None and _suppressed(email.to.lower()):
        log.info("e-mail em massa pulado: endereço devolvido antes", extra={"data": {"subject": email.subject}})
        return False
    today = utcnow().astimezone(local_tz()).date().isoformat()
    limit = settings.email_daily_cap - (TRANSACTIONAL_RESERVE if email.bulk else 0)
    if ratelimit.hit(f"email-day:{today}", 26 * 3600) > limit:
        raise EmailCapReached(today)
    _sender().send(email)
    return True


def render(title: str, paragraphs: list[str], highlight: str | None = None, button: tuple[str, str] | None = None) -> tuple[str, str]:
    """Build the plain-text and HTML bodies of a system e-mail."""
    settings = get_settings()
    text_parts = [title, "", *paragraphs]
    if highlight:
        text_parts += ["", highlight]
    if button:
        text_parts += ["", f"{button[0]}: {button[1]}"]
    text_parts += ["", "Ministério Estabelecendo o Reino", settings.public_url]
    text = "\n".join(text_parts)

    body = "".join(f'<p style="margin:0 0 16px;font-size:17px;line-height:1.5;color:#1D1D1F">{escape(p)}</p>' for p in paragraphs)
    if highlight:
        body += f'<p style="margin:8px 0 24px;font-size:34px;font-weight:700;letter-spacing:6px;color:#1D1D1F">{escape(highlight)}</p>'
    if button:
        body += (
            f'<p style="margin:8px 0 24px"><a href="{escape(button[1])}" style="display:inline-block;'
            "background:#C2410C;color:#FFFFFF;text-decoration:none;font-weight:600;font-size:17px;"
            f'padding:12px 22px;border-radius:12px">{escape(button[0])}</a></p>'
        )
    html = (
        '<!doctype html><html lang="pt-BR"><body style="margin:0;background:#F5F5F7;'
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,sans-serif\">"
        '<div style="max-width:520px;margin:0 auto;padding:32px 16px">'
        '<div style="background:#FFFFFF;border-radius:18px;padding:32px 28px">'
        f'<h1 style="margin:0 0 20px;font-size:24px;letter-spacing:-0.3px;color:#1D1D1F">{escape(title)}</h1>'
        f"{body}</div>"
        '<p style="margin:16px 0 0;font-size:13px;color:#6E6E73;text-align:center">'
        "Ministério Estabelecendo o Reino · São Paulo, SP</p></div></body></html>"
    )
    return text, html
