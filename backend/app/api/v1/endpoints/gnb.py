from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from geoalchemy2.elements import WKTElement
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.user import User

router = APIRouter()


class GNBCreateRequest(BaseModel):
    project_id: uuid.UUID
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    height: float = Field(default=25.0, gt=0)
    frequency_band: str = Field(default="n78")
    tx_power_dbm: float = Field(default=46.0, gt=0)
    antenna_gain_dbi: float = Field(default=15.0, ge=0, le=35)
    azimuth: int = Field(default=0, ge=0, le=359)
    tilt: int = Field(default=-4, ge=-20, le=20)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_gnb(
    payload: GNBCreateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    project_result = await session.execute(
        select(Project.id).where(Project.id == payload.project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    location_wkt = f"POINT Z({payload.lon} {payload.lat} {payload.height})"
    row = GNodeBPlan(
        project_id=payload.project_id,
        location=WKTElement(location_wkt, srid=4326),
        height_m=payload.height,
        azimuth=payload.azimuth,
        tilt=payload.tilt,
        tx_power_dbm=payload.tx_power_dbm,
        antenna_gain_dbi=payload.antenna_gain_dbi,
        frequency_band=payload.frequency_band,
        mechanical_tilt_deg=0.0,
        electrical_tilt_deg=0.0,
        antenna_pattern_type="omnidirectional",
        sector_config={},
        status="draft",
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)

    return {
        "id": str(row.id),
        "project_id": str(row.project_id),
        "lat": payload.lat,
        "lon": payload.lon,
        "height": float(row.height_m),
        "frequency_band": row.frequency_band,
        "tx_power_dbm": float(row.tx_power_dbm),
        "antenna_gain_dbi": float(row.antenna_gain_dbi),
    }
