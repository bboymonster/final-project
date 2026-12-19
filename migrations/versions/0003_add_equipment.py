"""Добавление оборудования переговорок (индивидуальное расширение)."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "equipment",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "resource_id",
            sa.BigInteger(),
            sa.ForeignKey("resources.id"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.UniqueConstraint("resource_id", "kind", name="uq_equipment_room_kind"),
        sa.CheckConstraint(
            "kind IN ('projector', 'board', 'video')",
            name="ck_equipment_kind",
        ),
    )
    op.create_index(
        "ix_equipment_kind_resource", "equipment", ["kind", "resource_id"]
    )


def downgrade():
    op.drop_index("ix_equipment_kind_resource", table_name="equipment")
    op.drop_table("equipment")
