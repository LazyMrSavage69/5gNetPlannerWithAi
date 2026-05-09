import uuid

from geoalchemy2 import Geometry
from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class GNodeBPlan(Base, UUIDTimestampMixin):
    __tablename__ = "gnodeb_plans"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location: Mapped[object] = mapped_column(Geometry("POINTZ", srid=4326), nullable=False)
    height_m: Mapped[float] = mapped_column(Float, nullable=False)
    azimuth: Mapped[int] = mapped_column(Integer, nullable=False)
    tilt: Mapped[int] = mapped_column(Integer, nullable=False)
    tx_power_dbm: Mapped[float] = mapped_column(Float, nullable=False)
    antenna_gain_dbi: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    mechanical_tilt_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    electrical_tilt_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    frequency_band: Mapped[str] = mapped_column(String(16), nullable=False, default="n78")
    antenna_pattern_type: Mapped[str] = mapped_column(String(32), nullable=False, default="omnidirectional")
    antenna_pattern_file: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sector_config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")

    project = relationship("Project", back_populates="gnodeb_plans")
    coverage_heatmaps = relationship(
        "CoverageHeatmap", back_populates="plan", cascade="all, delete-orphan"
    )
    simulation_results = relationship(
        "SimulationResult", back_populates="plan", cascade="all, delete-orphan"
    )
