"""Создание основных таблиц."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(120), nullable=False),
        sa.Column("role", sa.String(12), nullable=False),
    )

    op.create_table(
        "tokens",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "resources",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("capacity", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_resources_active_id", "resources", ["is_active", "id"])

    op.create_table(
        "bookings",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("resource_id", sa.BigInteger(), sa.ForeignKey("resources.id"), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("comment", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("calendar_data_stale", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("idempotency_key", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_data", postgresql.JSONB(), nullable=False),
        sa.Column("response_data", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_booking_idempotency"),
        sa.CheckConstraint("ends_at > starts_at", name="ck_booking_interval"),
        sa.CheckConstraint("status IN ('pending', 'confirmed', 'cancelled')", name="ck_booking_status"),
    )
    op.create_index("ix_bookings_user_start_id", "bookings", ["user_id", "starts_at", "id"])
    op.create_index("ix_bookings_user_created_id", "bookings", ["user_id", "created_at", "id"])
    op.create_index(
        "ix_bookings_user_ends_active",
        "bookings",
        ["user_id", "ends_at"],
        postgresql_where=sa.text("status IN ('pending', 'confirmed')"),
    )
    op.create_index(
        "ix_bookings_pending_created",
        "bookings",
        ["created_at"],
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_bookings_resource_start",
        "bookings",
        ["resource_id", "starts_at"],
        postgresql_where=sa.text("status <> 'cancelled'"),
    )


def downgrade():
    op.drop_index("ix_bookings_resource_start", table_name="bookings")
    op.drop_index("ix_bookings_pending_created", table_name="bookings")
    op.drop_index("ix_bookings_user_ends_active", table_name="bookings")
    op.drop_index("ix_bookings_user_created_id", table_name="bookings")
    op.drop_index("ix_bookings_user_start_id", table_name="bookings")
    op.drop_table("bookings")
    op.drop_index("ix_resources_active_id", table_name="resources")
    op.drop_table("resources")
    op.drop_table("tokens")
    op.drop_table("users")
