from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(12))


class AccessToken(Base):
    __tablename__ = "tokens"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (Index("ix_resources_active_id", "is_active", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    capacity: Mapped[int] = mapped_column(BigInteger)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_booking_idempotency"),
        CheckConstraint("ends_at > starts_at", name="ck_booking_interval"),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'cancelled')", name="ck_booking_status"
        ),
        Index("ix_bookings_user_start_id", "user_id", "starts_at", "id"),
        Index("ix_bookings_user_created_id", "user_id", "created_at", "id"),
        Index(
            "ix_bookings_user_ends_active",
            "user_id",
            "ends_at",
            postgresql_where=text("status IN ('pending', 'confirmed')"),
        ),
        Index("ix_bookings_pending_created", "created_at", postgresql_where=text("status = 'pending'")),
        Index(
            "ix_bookings_resource_start",
            "resource_id",
            "starts_at",
            postgresql_where=text("status <> 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(12))
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    calendar_data_stale: Mapped[bool] = mapped_column(default=False)
    idempotency_key: Mapped[UUID]
    request_data: Mapped[dict] = mapped_column(JSONB)
    response_data: Mapped[dict] = mapped_column(JSONB)


class Equipment(Base):
    __tablename__ = "equipment"
    __table_args__ = (
        UniqueConstraint("resource_id", "kind", name="uq_equipment_room_kind"),
        CheckConstraint(
            "kind IN ('projector', 'board', 'video')", name="ck_equipment_kind"
        ),
        Index("ix_equipment_kind_resource", "kind", "resource_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.id"))
    kind: Mapped[str] = mapped_column(String(20))
