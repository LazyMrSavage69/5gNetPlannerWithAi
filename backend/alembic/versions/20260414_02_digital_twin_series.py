"""digital twin time series storage

Revision ID: 20260414_02
Revises: 20260414_01
Create Date: 2026-04-14 11:31:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260414_02"
down_revision: Union[str, Sequence[str], None] = "20260414_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "digital_twin_series",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scenario_name", sa.String(length=64), nullable=False),
        sa.Column("heatmap_series", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ue_tracks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("kpi_series", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("free5gc_mock_kpi", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_digital_twin_series_project_id"),
        "digital_twin_series",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_digital_twin_series_scenario_name"),
        "digital_twin_series",
        ["scenario_name"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_digital_twin_series_scenario_name"), table_name="digital_twin_series")
    op.drop_index(op.f("ix_digital_twin_series_project_id"), table_name="digital_twin_series")
    op.drop_table("digital_twin_series")
