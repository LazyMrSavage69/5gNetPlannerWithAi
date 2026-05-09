import uuid

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDTimestampMixin


class RFMeasurement(Base, UUIDTimestampMixin):
    __tablename__ = "rf_measurements"

    dataset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    radio: Mapped[str] = mapped_column(String(32), nullable=False, default="NR")
    mcc: Mapped[int | None] = mapped_column(nullable=True)
    mnc: Mapped[int | None] = mapped_column(nullable=True)
    tac_lac: Mapped[int | None] = mapped_column(nullable=True)
    cell_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    frequency_band: Mapped[str] = mapped_column(String(16), nullable=False, default="n78")

    gps_lat: Mapped[float] = mapped_column(Float, nullable=False)
    gps_lon: Mapped[float] = mapped_column(Float, nullable=False)
    tower_lat: Mapped[float] = mapped_column(Float, nullable=False)
    tower_lon: Mapped[float] = mapped_column(Float, nullable=False)

    measured_rsrp: Mapped[float] = mapped_column(Float, nullable=False)
    rsrq: Mapped[float] = mapped_column(Float, nullable=False, default=-14.0)
    snr: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    ue_speed: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    distance_to_tower: Mapped[float | None] = mapped_column(Float, nullable=True)
    tower_density: Mapped[float | None] = mapped_column(Float, nullable=True)
    building_height_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    physics_predicted_rsrp: Mapped[float | None] = mapped_column(Float, nullable=True)
    residual: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
