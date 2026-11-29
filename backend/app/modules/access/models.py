from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class Role(IdMixin, Base):
    """A column of the permission matrix. The grants themselves live in ``access.catalog``."""

    __tablename__ = "role"

    key: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    # Pastor, pastor presidente, tesouraria e conselho fiscal: need the senior pastor's approval.
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_mfa: Mapped[bool] = mapped_column(Boolean, default=False)
    # Implicit roles (visitante, membro) come from the person's status, never from an assignment.
    is_implicit: Mapped[bool] = mapped_column(Boolean, default=False)
    allowed_scopes: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list)


class RoleAssignment(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "role_assignment"

    account_id: Mapped[int] = mapped_column(ForeignKey("user_account.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("role.id"))
    # church, network, supervision, cell, ministry, event, course_class
    scope_type: Mapped[str] = mapped_column(String(20), default="church")
    scope_id: Mapped[int | None] = mapped_column(BigInteger)
    # pending until the senior pastor approves a sensitive role; active; revoked
    status: Mapped[str] = mapped_column(String(10), default="active")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id", ondelete="SET NULL"))
    approved_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id", ondelete="SET NULL"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
