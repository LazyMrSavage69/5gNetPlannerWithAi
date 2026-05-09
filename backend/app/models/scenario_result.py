import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class ScenarioResult(Base, UUIDTimestampMixin):
    __tablename__ = "scenario_results"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    antenna_layout: Mapped[list] = mapped_column(JSONB, nullable=False)
    kpi_results: Mapped[dict] = mapped_column(JSONB, nullable=False)
    heatmap_output: Mapped[dict] = mapped_column(JSONB, nullable=False)

    project = relationship("Project")
