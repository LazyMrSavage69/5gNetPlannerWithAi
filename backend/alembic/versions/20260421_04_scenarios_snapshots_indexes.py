"""add scenarios snapshots and performance indexes

Revision ID: 20260421_04
Revises: 20260414_03
Create Date: 2026-04-21 09:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260421_04"
down_revision: Union[str, Sequence[str], None] = "20260414_03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scenarios",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=512), nullable=True),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rsrp_heatmap", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sinr_heatmap", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("kpi_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "name", name="uq_scenarios_project_name"),
    )
    op.create_index(op.f("ix_scenarios_project_id"), "scenarios", ["project_id"], unique=False)

    op.create_table(
        "snapshots",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scenario_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("gnodeb_layout", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("simulation_results", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("kpi_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_snapshots_project_id"), "snapshots", ["project_id"], unique=False)
    op.create_index(op.f("ix_snapshots_scenario_id"), "snapshots", ["scenario_id"], unique=False)

    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_gnodeb_plans_location_gist ON gnodeb_plans USING GIST (location)"
    )
    op.create_index(
        "ix_coverage_heatmaps_created_at",
        "coverage_heatmaps",
        ["created_at"],
        unique=False,
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF to_regclass('public.coverage_result') IS NOT NULL THEN
                CREATE INDEX IF NOT EXISTS ix_coverage_result_created_at ON coverage_result (created_at);
            ELSIF to_regclass('public.scenario_results') IS NOT NULL THEN
                CREATE INDEX IF NOT EXISTS ix_scenario_results_created_at ON scenario_results (created_at);
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_coverage_result_created_at")
    op.execute("DROP INDEX IF EXISTS ix_scenario_results_created_at")
    op.drop_index("ix_coverage_heatmaps_created_at", table_name="coverage_heatmaps")
    op.execute("DROP INDEX IF EXISTS ix_gnodeb_plans_location_gist")

    op.drop_index(op.f("ix_snapshots_scenario_id"), table_name="snapshots")
    op.drop_index(op.f("ix_snapshots_project_id"), table_name="snapshots")
    op.drop_table("snapshots")

    op.drop_index(op.f("ix_scenarios_project_id"), table_name="scenarios")
    op.drop_table("scenarios")
