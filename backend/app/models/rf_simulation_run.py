import uuid

from sqlalchemy import Float, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class RFSimulationRun(Base, UUIDTimestampMixin):
    __tablename__ = "rf_simulation_runs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    threshold_dbm: Mapped[float] = mapped_column(Float, nullable=False, default=-80.0)
    use_hybrid: Mapped[bool] = mapped_column(nullable=False, default=False)
    heatmap_geojson: Mapped[dict] = mapped_column(JSONB, nullable=False)
    coverage_stats: Mapped[dict] = mapped_column(JSONB, nullable=False)
    interference_matrix: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    coverage_holes_geojson: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    project = relationship("Project")
