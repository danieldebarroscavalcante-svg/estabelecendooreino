"""Notifications: the in-app center, Web Push, segmented announcements and e-mail bounces (M6: F1-32 to F1-34)."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class Notification(IdMixin, PublicIdMixin, Base):
    """One item of a person's notification center."""

    __tablename__ = "notification"
    __table_args__ = (Index("ix_notification_person_created", "person_id", "created_at"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"))
    topic: Mapped[str] = mapped_column(String(30))  # avisos, escalas, eventos, contribuicoes, cuidado
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(String(600))
    url: Mapped[str | None] = mapped_column(String(300))
    announcement_id: Mapped[int | None] = mapped_column(ForeignKey("announcement.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationPreference(IdMixin, Base):
    """A topic the person turned off for push. No row means on."""

    __tablename__ = "notification_preference"
    __table_args__ = (UniqueConstraint("person_id", "topic"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"))
    topic: Mapped[str] = mapped_column(String(30))
    push: Mapped[bool] = mapped_column(Boolean, default=True)


class PushSubscription(IdMixin, TimestampMixin, Base):
    """A browser or installed app that accepts Web Push for the person."""

    __tablename__ = "push_subscription"
    __table_args__ = (Index("ix_push_subscription_person", "person_id"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"))
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Announcement(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A notice to a segment of the church, sent now or at a scheduled time (F1-33)."""

    __tablename__ = "announcement"
    __table_args__ = (Index("ix_announcement_status_send_at", "status", "send_at"),)

    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(300))
    # {"everyone": bool, "cells": [ids], "ministries": [ids], "statuses": [keys], "age_min": int, "age_max": int}
    audience: Mapped[dict] = mapped_column(JSONB, default=dict)
    send_email: Mapped[bool] = mapped_column(Boolean, default=False)
    send_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="agendado")  # agendado, enviado, cancelado
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recipients: Mapped[int] = mapped_column(Integer, default=0)
    author_account_id: Mapped[int | None] = mapped_column(BigInteger)
    author_person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id", ondelete="SET NULL"))


class EmailBounce(IdMixin, Base):
    """An address that came back (read from the "Devoluções" folder by IMAP, ADR 0010). Bulk e-mail skips it."""

    __tablename__ = "email_bounce"

    email: Mapped[str] = mapped_column(String(255), unique=True)
    reason: Mapped[str | None] = mapped_column(String(300))
    bounced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
