"""calibration profiles

Revision ID: 20260414_03
Revises: 20260414_02
Create Date: 2026-04-14 11:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260414_03"
down_revision: Union[str, Sequence[str], None] = "20260414_02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "calibration_profiles",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("scenario_name", sa.String(length=64), nullable=True),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("error_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_calibration_profiles_project_id"),
        "calibration_profiles",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_calibration_profiles_scenario_name"),
        "calibration_profiles",
        ["scenario_name"],
        unique=False,
    )
    op.create_index(
        op.f("ix_calibration_profiles_source"),
        "calibration_profiles",
        ["source"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_calibration_profiles_source"), table_name="calibration_profiles")
    op.drop_index(op.f("ix_calibration_profiles_scenario_name"), table_name="calibration_profiles")
    op.drop_index(op.f("ix_calibration_profiles_project_id"), table_name="calibration_profiles")
    op.drop_table("calibration_profiles")
