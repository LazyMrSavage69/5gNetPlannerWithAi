import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GNodeBPlanCreate(BaseModel):
    location_wkt: str | None = Field(default=None, description="POINT or POINT Z WKT in SRID 4326")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    height_m: float = Field(gt=0)
    azimuth: int = Field(ge=0, le=359)
    tilt: int = Field(ge=-20, le=20)
    tx_power_dbm: float = Field(gt=0)
    antenna_gain_dbi: float = Field(default=15.0, ge=0, le=35)
    mechanical_tilt_deg: float = Field(default=0.0, ge=0, le=20)
    electrical_tilt_deg: float = Field(default=0.0, ge=0, le=10)
    frequency_band: str = Field(default="n78", pattern=r"^(n1|n3|n28|n78|n258|n260)$")
    antenna_pattern_type: str = Field(default="omnidirectional", pattern=r"^(omnidirectional|msi|nsma)$")
    antenna_pattern_file: str | None = None
    sector_config: dict = Field(default_factory=dict)
    status: str = "draft"


class GNodeBPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    latitude: float | None = None
    longitude: float | None = None
    height_m: float
    azimuth: int
    tilt: int
    tx_power_dbm: float
    antenna_gain_dbi: float
    mechanical_tilt_deg: float
    electrical_tilt_deg: float
    frequency_band: str
    antenna_pattern_type: str
    antenna_pattern_file: str | None
    sector_config: dict
    status: str
    created_at: datetime
