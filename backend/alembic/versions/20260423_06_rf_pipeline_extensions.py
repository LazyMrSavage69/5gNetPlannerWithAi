"""rf pipeline extensions: POINT Z, measurements, simulation runs, training logs

Revision ID: 20260423_06
Revises: 20260421_05
Create Date: 2026-04-23 09:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20260423_06"
down_revision: Union[str, Sequence[str], None] = "20260421_05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gnodeb_plans",
        sa.Column("antenna_gain_dbi", sa.Float(), nullable=False, server_default="15"),
    )
    op.alter_column("gnodeb_plans", "antenna_gain_dbi", server_default=None)

    op.alter_column(
        "gnodeb_plans",
        "location",
        type_=Geometry("POINTZ", srid=4326),
        postgresql_using="ST_Force3D(location)",
    )

    op.create_table(
        "rf_simulation_runs",
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("threshold_dbm", sa.Float(), nullable=False, server_default="-80"),
        sa.Column("use_hybrid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("heatmap_geojson", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("coverage_stats", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("interference_matrix", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("coverage_holes_geojson", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rf_simulation_runs_project_id"), "rf_simulation_runs", ["project_id"], unique=False)

    op.create_table(
        "rf_measurements",
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("radio", sa.String(length=32), nullable=False, server_default="NR"),
        sa.Column("mcc", sa.Integer(), nullable=True),
        sa.Column("mnc", sa.Integer(), nullable=True),
        sa.Column("tac_lac", sa.Integer(), nullable=True),
        sa.Column("cell_id", sa.String(length=64), nullable=True),
        sa.Column("frequency_band", sa.String(length=16), nullable=False, server_default="n78"),
        sa.Column("gps_lat", sa.Float(), nullable=False),
        sa.Column("gps_lon", sa.Float(), nullable=False),
        sa.Column("tower_lat", sa.Float(), nullable=False),
        sa.Column("tower_lon", sa.Float(), nullable=False),
        sa.Column("measured_rsrp", sa.Float(), nullable=False),
        sa.Column("rsrq", sa.Float(), nullable=False, server_default="-14"),
        sa.Column("snr", sa.Float(), nullable=False, server_default="5"),
        sa.Column("ue_speed", sa.Float(), nullable=False, server_default="0"),
        sa.Column("distance_to_tower", sa.Float(), nullable=True),
        sa.Column("tower_density", sa.Float(), nullable=True),
        sa.Column("building_height_mean", sa.Float(), nullable=True),
        sa.Column("physics_predicted_rsrp", sa.Float(), nullable=True),
        sa.Column("residual", sa.Float(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rf_measurements_dataset_id"), "rf_measurements", ["dataset_id"], unique=False)
    op.create_index(op.f("ix_rf_measurements_cell_id"), "rf_measurements", ["cell_id"], unique=False)
    op.create_index(op.f("ix_rf_measurements_residual"), "rf_measurements", ["residual"], unique=False)

    op.create_table(
        "training_runs",
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("train_size", sa.Integer(), nullable=False),
        sa.Column("test_size", sa.Integer(), nullable=False),
        sa.Column("mae", sa.Float(), nullable=False),
        sa.Column("rmse", sa.Float(), nullable=False),
        sa.Column("r2", sa.Float(), nullable=False),
        sa.Column("model_object_name", sa.String(length=512), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("training_runs")
    op.drop_index(op.f("ix_rf_measurements_residual"), table_name="rf_measurements")
    op.drop_index(op.f("ix_rf_measurements_cell_id"), table_name="rf_measurements")
    op.drop_index(op.f("ix_rf_measurements_dataset_id"), table_name="rf_measurements")
    op.drop_table("rf_measurements")
    op.drop_index(op.f("ix_rf_simulation_runs_project_id"), table_name="rf_simulation_runs")
    op.drop_table("rf_simulation_runs")

    op.alter_column(
        "gnodeb_plans",
        "location",
        type_=Geometry("POINT", srid=4326),
        postgresql_using="ST_Force2D(location)",
    )
    op.drop_column("gnodeb_plans", "antenna_gain_dbi")
