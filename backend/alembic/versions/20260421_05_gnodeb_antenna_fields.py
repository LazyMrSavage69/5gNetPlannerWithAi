"""add gnodeb antenna configuration columns

Revision ID: 20260421_05
Revises: 20260421_04
Create Date: 2026-04-21 09:34:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260421_05"
down_revision: Union[str, Sequence[str], None] = "20260421_04"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gnodeb_plans",
        sa.Column("mechanical_tilt_deg", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "gnodeb_plans",
        sa.Column("electrical_tilt_deg", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "gnodeb_plans",
        sa.Column("frequency_band", sa.String(length=16), nullable=False, server_default="n78"),
    )
    op.add_column(
        "gnodeb_plans",
        sa.Column(
            "antenna_pattern_type",
            sa.String(length=32),
            nullable=False,
            server_default="omnidirectional",
        ),
    )
    op.add_column("gnodeb_plans", sa.Column("antenna_pattern_file", sa.String(length=512), nullable=True))
    op.add_column(
        "gnodeb_plans",
        sa.Column(
            "sector_config",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )

    op.alter_column("gnodeb_plans", "mechanical_tilt_deg", server_default=None)
    op.alter_column("gnodeb_plans", "electrical_tilt_deg", server_default=None)
    op.alter_column("gnodeb_plans", "frequency_band", server_default=None)
    op.alter_column("gnodeb_plans", "antenna_pattern_type", server_default=None)
    op.alter_column("gnodeb_plans", "sector_config", server_default=None)


def downgrade() -> None:
    op.drop_column("gnodeb_plans", "sector_config")
    op.drop_column("gnodeb_plans", "antenna_pattern_file")
    op.drop_column("gnodeb_plans", "antenna_pattern_type")
    op.drop_column("gnodeb_plans", "frequency_band")
    op.drop_column("gnodeb_plans", "electrical_tilt_deg")
    op.drop_column("gnodeb_plans", "mechanical_tilt_deg")
