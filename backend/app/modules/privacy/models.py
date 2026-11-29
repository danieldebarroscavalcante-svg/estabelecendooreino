from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class LegalDocument(IdMixin, Base):
    """A published version of the terms of use or the privacy policy. Never edited, only superseded."""

    __tablename__ = "legal_document"
    __table_args__ = (UniqueConstraint("kind", "version"),)

    kind: Mapped[str] = mapped_column(String(20))  # termos, privacidade
    version: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(150))
    content_md: Mapped[str] = mapped_column(Text)
    content_sha256: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LegalAcceptance(IdMixin, Base):
    __tablename__ = "legal_acceptance"
    __table_args__ = (UniqueConstraint("person_id", "document_id"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("legal_document.id"))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))


class Consent(IdMixin, Base):
    """Consent per purpose. Revoking closes the row; granting again opens a new one (history kept)."""

    __tablename__ = "consent"

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(40))
    legal_basis: Mapped[str] = mapped_column(String(80))
    # Who gave it: the person, or the guardian for a child (LGPD art. 14).
    given_by_person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"))
    policy_version: Mapped[str | None] = mapped_column(String(20))
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DataSubjectRequest(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A data subject request under LGPD art. 18 (access, correction, deletion)."""

    __tablename__ = "data_subject_request"

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # acesso, correcao, exclusao
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="aberto")  # aberto, concluido, recusado
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id", ondelete="SET NULL"))
    resolution_note: Mapped[str | None] = mapped_column(Text)
