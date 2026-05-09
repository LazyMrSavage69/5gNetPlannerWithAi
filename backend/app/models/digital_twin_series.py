import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class DigitalTwinSeries(Base, UUIDTimestampMixin):
    __tablename__ = "digital_twin_series"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    heatmap_series: Mapped[list] = mapped_column(JSONB, nullable=False)
    ue_tracks: Mapped[list] = mapped_column(JSONB, nullable=False)
    kpi_series: Mapped[list] = mapped_column(JSONB, nullable=False)
    summary: Mapped[dict] = mapped_column(JSONB, nullable=False)
    free5gc_mock_kpi: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    project = relationship("Project")
