"""Messages with private notes, scheduled devotionals and reading plans (M6: F1-35 to F1-38)."""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class Series(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "message_series"

    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(300))


class Message(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A sermon: video is the YouTube link, audio a link too (files wait for the R2 bucket), the outline is text."""

    __tablename__ = "message"
    __table_args__ = (Index("ix_message_preached_on", "preached_on"),)

    series_id: Mapped[int | None] = mapped_column(ForeignKey("message_series.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(150))
    preacher: Mapped[str | None] = mapped_column(String(120))
    preached_on: Mapped[date] = mapped_column(Date)
    youtube_url: Mapped[str | None] = mapped_column(String(300))
    audio_url: Mapped[str | None] = mapped_column(String(500))
    outline: Mapped[str | None] = mapped_column(Text)  # the sketch, plain text with blank lines between blocks
    references: Mapped[list] = mapped_column(JSONB, default=list)  # ["João 3.16-21"]
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)


class MessageNote(IdMixin, TimestampMixin, Base):
    """A person's private note on a message. Only the owner ever reads it."""

    __tablename__ = "message_note"
    __table_args__ = (UniqueConstraint("person_id", "message_id"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"))
    message_id: Mapped[int] = mapped_column(ForeignKey("message.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(Text)


class Devotional(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """Published on a day: shows at the top of the app that day."""

    __tablename__ = "devotional"
    __table_args__ = (Index("ix_devotional_publish_on", "publish_on"),)

    publish_on: Mapped[date] = mapped_column(Date, unique=True)
    title: Mapped[str] = mapped_column(String(150))
    reference: Mapped[str | None] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(Text)
    author: Mapped[str | None] = mapped_column(String(120))


class ReadingPlan(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "reading_plan"

    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ReadingPlanDay(IdMixin, Base):
    __tablename__ = "reading_plan_day"
    __table_args__ = (UniqueConstraint("plan_id", "day_number"),)

    plan_id: Mapped[int] = mapped_column(ForeignKey("reading_plan.id", ondelete="CASCADE"))
    day_number: Mapped[int] = mapped_column(Integer)
    references: Mapped[list] = mapped_column(JSONB, default=list)  # ["Gênesis 1", "Salmos 1"]


class ReadingEnrollment(IdMixin, TimestampMixin, Base):
    __tablename__ = "reading_enrollment"
    __table_args__ = (UniqueConstraint("person_id", "plan_id"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id", ondelete="CASCADE"))
    plan_id: Mapped[int] = mapped_column(ForeignKey("reading_plan.id", ondelete="CASCADE"))
    started_on: Mapped[date] = mapped_column(Date)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReadingProgress(IdMixin, Base):
    """A day of the plan the person marked as read, and when."""

    __tablename__ = "reading_progress"
    __table_args__ = (UniqueConstraint("enrollment_id", "day_number"),)

    enrollment_id: Mapped[int] = mapped_column(ForeignKey("reading_enrollment.id", ondelete="CASCADE"))
    day_number: Mapped[int] = mapped_column(Integer)
    read_on: Mapped[date] = mapped_column(Date)
