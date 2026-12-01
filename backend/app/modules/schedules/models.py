from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class ScheduleTemplate(IdMixin, TimestampMixin, Base):
    """How many people of each function a ministry needs in a fixed service (F1-25)."""

    __tablename__ = "schedule_template"
    __table_args__ = (UniqueConstraint("ministry_id", "service_template_id"),)

    ministry_id: Mapped[int] = mapped_column(ForeignKey("ministry.id", ondelete="CASCADE"))
    service_template_id: Mapped[int] = mapped_column(ForeignKey("service_template.id", ondelete="CASCADE"))
    # {function_id: quantity}
    needs: Mapped[dict] = mapped_column(JSONB, default=dict)


class Schedule(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """The schedule of one ministry for one service occurrence."""

    __tablename__ = "schedule"
    __table_args__ = (UniqueConstraint("ministry_id", "service_id"),)

    ministry_id: Mapped[int] = mapped_column(ForeignKey("ministry.id"))
    service_id: Mapped[int] = mapped_column(ForeignKey("service.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default="rascunho")  # rascunho, publicada
    needs: Mapped[dict] = mapped_column(JSONB, default=dict)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ScheduleAssignment(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "schedule_assignment"
    __table_args__ = (
        # Declined or swapped rows stay as history; only one active row per person and function.
        Index(
            "uq_schedule_assignment_active",
            "schedule_id",
            "person_id",
            "function_id",
            unique=True,
            postgresql_where=text("status IN ('pendente', 'confirmado')"),
        ),
        Index("ix_schedule_assignment_person", "person_id"),
    )

    schedule_id: Mapped[int] = mapped_column(ForeignKey("schedule.id", ondelete="CASCADE"))
    function_id: Mapped[int] = mapped_column(ForeignKey("ministry_function.id"))
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    status: Mapped[str] = mapped_column(String(20), default="pendente")  # pendente, confirmado, recusado, trocado
    decline_reason: Mapped[str | None] = mapped_column(String(200))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SwapRequest(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A volunteer asks a colleague to take their place; the colleague accepts and the leader approves (F1-26)."""

    __tablename__ = "swap_request"

    assignment_id: Mapped[int] = mapped_column(ForeignKey("schedule_assignment.id", ondelete="CASCADE"))
    colleague_person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    status: Mapped[str] = mapped_column(String(30), default="aguardando_colega")  # aguardando_colega, aguardando_lider, aprovada, recusada, cancelada
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by_account_id: Mapped[int | None] = mapped_column(BigInteger)


class AvailabilityBlock(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A period when the volunteer cannot serve (trip, work, health)."""

    __tablename__ = "availability_block"
    __table_args__ = (Index("ix_availability_block_person", "person_id", "ends_on"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(120))
