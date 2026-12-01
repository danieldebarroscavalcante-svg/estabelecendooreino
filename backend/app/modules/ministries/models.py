from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class Ministry(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A ministry (LOUVOR MER, DIACONIA...) or a department inside one (F1-24)."""

    __tablename__ = "ministry"

    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(20), default="ministerio")  # ministerio, departamento
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("ministry.id"))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MinistryFunction(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A function people serve in, such as voz, guitarra or som. Schedules are built by function."""

    __tablename__ = "ministry_function"
    __table_args__ = (UniqueConstraint("ministry_id", "name"),)

    ministry_id: Mapped[int] = mapped_column(ForeignKey("ministry.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MinistryMembership(IdMixin, TimestampMixin, Base):
    __tablename__ = "ministry_membership"
    __table_args__ = (
        Index("uq_ministry_membership_active", "ministry_id", "person_id", unique=True, postgresql_where=text("left_on is null")),
        Index("ix_ministry_membership_person", "person_id"),
    )

    ministry_id: Mapped[int] = mapped_column(ForeignKey("ministry.id"))
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    joined_on: Mapped[date] = mapped_column(Date)
    left_on: Mapped[date | None] = mapped_column(Date)


class MinistryMemberFunction(IdMixin, Base):
    """The functions a member can take in the schedules of the ministry."""

    __tablename__ = "ministry_member_function"
    __table_args__ = (UniqueConstraint("membership_id", "function_id"),)

    membership_id: Mapped[int] = mapped_column(ForeignKey("ministry_membership.id", ondelete="CASCADE"))
    function_id: Mapped[int] = mapped_column(ForeignKey("ministry_function.id", ondelete="CASCADE"))
