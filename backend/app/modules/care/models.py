from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class JourneyTrack(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A path a person walks in the church, such as "Conexão" (F1-13). Editable in the panel."""

    __tablename__ = "journey_track"

    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    # New visitors enter the default track on their own.
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class JourneyStep(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "journey_step"

    track_id: Mapped[int] = mapped_column(ForeignKey("journey_track.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(80))
    sla_hours: Mapped[int | None] = mapped_column(Integer)
    # How the step completes: manual, contato (consolidation task), celula (first MER HOME presence),
    # culto:<name> (first presence in that service), batismo, membresia, ministerio.
    completion: Mapped[str] = mapped_column(String(60), default="manual")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class JourneyEnrollment(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "journey_enrollment"
    __table_args__ = (Index("uq_journey_enrollment_active", "person_id", "track_id", unique=True, postgresql_where=text("status = 'ativo'")),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    track_id: Mapped[int] = mapped_column(ForeignKey("journey_track.id"))
    status: Mapped[str] = mapped_column(String(20), default="ativo")  # ativo, concluido, encerrado
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JourneyStepProgress(IdMixin, Base):
    __tablename__ = "journey_step_progress"
    __table_args__ = (Index("uq_journey_step_progress", "enrollment_id", "step_id", unique=True),)

    enrollment_id: Mapped[int] = mapped_column(ForeignKey("journey_enrollment.id", ondelete="CASCADE"))
    step_id: Mapped[int] = mapped_column(ForeignKey("journey_step.id", ondelete="CASCADE"))
    done_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    done_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    automatic: Mapped[bool] = mapped_column(Boolean, default=False)


class FollowUpTask(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """First contact with a visitor (F1-14): 48 h, then the leader at 72 h, then a pastor at 5 days."""

    __tablename__ = "follow_up_task"
    __table_args__ = (Index("ix_follow_up_task_open", "done_at", "assignee_person_id"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    enrollment_id: Mapped[int | None] = mapped_column(ForeignKey("journey_enrollment.id"))
    assignee_person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id"))
    escalation_level: Mapped[int] = mapped_column(Integer, default=0)  # 0 consolidator, 1 leader, 2 pastor
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    done_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    outcome: Mapped[str | None] = mapped_column(String(30))


class AbsenceAlert(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A member without presence for some weeks (F1-23). Closes when someone makes contact or the person returns."""

    __tablename__ = "absence_alert"
    __table_args__ = (Index("uq_absence_alert_open", "person_id", unique=True, postgresql_where=text("status = 'aberto'")),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    cell_id: Mapped[int | None] = mapped_column(BigInteger)
    weeks_absent: Mapped[int] = mapped_column(Integer)
    last_presence_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="aberto")  # aberto, contatado, voltou
    outcome: Mapped[str | None] = mapped_column(String(30))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
