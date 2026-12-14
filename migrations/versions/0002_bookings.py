from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "bookings",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("resource_id", sa.BigInteger(), sa.ForeignKey("resources.id"), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("comment", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("calendar_data_stale", sa.Boolean(), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("original_response", sa.JSON(), nullable=False),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_booking_idempotency"),
        sa.CheckConstraint("ends_at > starts_at", name="ck_booking_interval"),
        sa.CheckConstraint("status IN ('pending', 'confirmed', 'cancelled')", name="ck_booking_status"),
    )
    op.execute("""
        ALTER TABLE bookings ADD CONSTRAINT booking_no_overlap
        EXCLUDE USING gist
        (resource_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&)
        WHERE (status <> 'cancelled')
    """)
    op.create_index("ix_bookings_user_start_id", "bookings", ["user_id", "starts_at", "id"])
    op.create_index("ix_bookings_user_created_id", "bookings", ["user_id", "created_at", "id"])
    op.create_index(
        "ix_bookings_room_active_start",
        "bookings", ["resource_id", "starts_at"],
        postgresql_where=sa.text("status <> 'cancelled'"),
    )
    op.create_index(
        "ix_bookings_pending_created",
        "bookings", ["created_at"],
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade():
    op.drop_table("bookings")
