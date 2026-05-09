import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class Snapshot(Base, UUIDTimestampMixin):
    __tablename__ = "snapshots"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True, index=True
    )
    label: Mapped[str] = mapped_column(String(128), nullable=False, default="snapshot")
    gnodeb_layout: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    simulation_results: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    kpi_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    project = relationship("Project", back_populates="snapshots")
    scenario = relationship("Scenario", back_populates="snapshots")
