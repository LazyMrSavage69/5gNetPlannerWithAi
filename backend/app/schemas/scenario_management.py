import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    config: dict = Field(default_factory=dict)
    rsrp_heatmap: dict | None = None
    sinr_heatmap: dict | None = None
    kpi_snapshot: dict | None = None


class ScenarioUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    config: dict | None = None
    rsrp_heatmap: dict | None = None
    sinr_heatmap: dict | None = None
    kpi_snapshot: dict | None = None


class ScenarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str | None
    config: dict
    rsrp_heatmap: dict | None
    sinr_heatmap: dict | None
    kpi_snapshot: dict | None
    created_at: datetime


class SnapshotCreate(BaseModel):
    scenario_id: uuid.UUID | None = None
    label: str = Field(default="snapshot", min_length=1, max_length=128)
    gnodeb_layout: list = Field(default_factory=list)
    simulation_results: dict = Field(default_factory=dict)
    kpi_snapshot: dict = Field(default_factory=dict)


class SnapshotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    scenario_id: uuid.UUID | None
    label: str
    gnodeb_layout: list
    simulation_results: dict
    kpi_snapshot: dict
    created_at: datetime


class ScenarioCompareRequest(BaseModel):
    left_scenario_id: uuid.UUID
    right_scenario_id: uuid.UUID


class ScenarioCompareResponse(BaseModel):
    left: ScenarioRead
    right: ScenarioRead
    metric_deltas: dict[str, float]
