"""Add buildings table

Revision ID: 20260423_07
Revises: 20260423_06_rf_pipeline_extensions
Create Date: 2026-04-23 09:00:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260423_07"
down_revision = "20260423_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create buildings table
    op.create_table(
        "buildings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False, default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("footprint", sa.Text(), nullable=False),
        sa.Column("height_m", sa.DECIMAL(precision=8, scale=2), nullable=False, default=10.0),
        sa.Column("osm_id", sa.BigInteger(), nullable=True),
        sa.Column("building_type", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False, server_default=sa.text("NOW()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    )
    
    # Create indexes
    op.create_index("ix_buildings_project_id", "buildings", ["project_id"])
    op.create_index("ix_buildings_osm_id", "buildings", ["osm_id"])


def downgrade() -> None:
    op.drop_table("buildings")
