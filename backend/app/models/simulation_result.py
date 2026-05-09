import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class SimulationResult(Base, UUIDTimestampMixin):
    __tablename__ = "simulation_results"

    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("gnodeb_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pdu_success_rate: Mapped[float] = mapped_column(Float, nullable=False)
    avg_throughput_mbps: Mapped[float] = mapped_column(Float, nullable=False)
    attach_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    ran_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    plan = relationship("GNodeBPlan", back_populates="simulation_results")
