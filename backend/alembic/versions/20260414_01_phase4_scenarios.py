"""phase4 scenarios and project status

Revision ID: 20260414_01
Revises:
Create Date: 2026-04-14 11:18:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260414_01"
down_revision: Union[str, Sequence[str], None] = "20260414_00"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"))
    op.alter_column("projects", "status", server_default=None)

    op.create_table(
        "scenario_results",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scenario_name", sa.String(length=64), nullable=False),
        sa.Column("antenna_layout", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("kpi_results", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("heatmap_output", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scenario_results_project_id"), "scenario_results", ["project_id"], unique=False)
    op.create_index(
        op.f("ix_scenario_results_scenario_name"), "scenario_results", ["scenario_name"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_scenario_results_scenario_name"), table_name="scenario_results")
    op.drop_index(op.f("ix_scenario_results_project_id"), table_name="scenario_results")
    op.drop_table("scenario_results")
    op.drop_column("projects", "status")
