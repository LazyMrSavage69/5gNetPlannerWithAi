import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class Scenario(Base, UUIDTimestampMixin):
    __tablename__ = "scenarios"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_scenarios_project_name"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(String(512), nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    rsrp_heatmap: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    sinr_heatmap: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    kpi_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    project = relationship("Project", back_populates="scenarios")
    snapshots = relationship("Snapshot", back_populates="scenario", cascade="all, delete-orphan")
