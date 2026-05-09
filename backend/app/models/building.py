from __future__ import annotations

import uuid

from sqlalchemy import DECIMAL, BigInteger, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    footprint: Mapped[str] = mapped_column(Text, nullable=False)  # WKT representation
    height_m: Mapped[float] = mapped_column(DECIMAL(8, 2), nullable=False, default=10.0)
    osm_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    building_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)  # TIMESTAMPTZ as string
