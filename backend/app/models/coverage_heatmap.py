import enum
import uuid

from geoalchemy2 import Geometry
from sqlalchemy import Enum, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDTimestampMixin


class CoverageMetricType(str, enum.Enum):
    RSRP = "RSRP"
    RSRQ = "RSRQ"
    SINR = "SINR"


class CoverageHeatmap(Base, UUIDTimestampMixin):
    __tablename__ = "coverage_heatmaps"

    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("gnodeb_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric_type: Mapped[CoverageMetricType] = mapped_column(
        Enum(CoverageMetricType, name="metric_type_enum"), nullable=False
    )
    grid: Mapped[object] = mapped_column(Geometry("MULTIPOINT", srid=4326), nullable=False)
    values: Mapped[dict] = mapped_column(JSONB, nullable=False)

    plan = relationship("GNodeBPlan", back_populates="coverage_heatmaps")
