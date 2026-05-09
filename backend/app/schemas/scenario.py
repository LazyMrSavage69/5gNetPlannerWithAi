import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ScenarioResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    scenario_name: str
    antenna_layout: list
    kpi_results: dict
    heatmap_output: dict
    created_at: datetime


class ScenarioCompareRow(BaseModel):
    scenario: str
    coverage_pct: float
    avg_sinr_db: float
    antenna_count: int
    cost_estimation: float
