import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    city_name: str = Field(min_length=1, max_length=255)
    bbox_wkt: str = Field(description="POLYGON WKT in SRID 4326")


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    city_name: str
    created_at: datetime
