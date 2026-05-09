from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float


class GNodeBInput(BaseModel):
    id: str
    lat: float
    lon: float
    height_m: float = 25.0
    tx_power_dbm: float = 46.0
    antenna_gain_dbi: float = 15.0
    azimuth: float = 0.0
    tilt: float = 0.0
    freq_ghz: float = 3.5
    scenario: Literal["UMa", "UMi", "Suburban", "Rural"] = "UMa"
    environment: Literal["urban", "dense_urban", "suburban", "rural"] = "urban"
    cell_type: Literal["macro", "micro"] = "macro"
    path_loss_exponent: float = 4.0
    shadow_std_db: float = 8.0
    reference_distance_m: float = 10.0


class RFComputeRequest(BaseModel):
    project_id: str
    gnodeb_plans: list[GNodeBInput]
    bbox: BoundingBox
    grid_resolution_m: float = Field(default=10.0, ge=5.0, le=50.0)
    resolution_m: float | None = Field(default=None, gt=1.0)
    use_hybrid: bool = False
    environment: Literal["urban", "dense_urban", "suburban", "rural"] = "urban"
    cell_type: Literal["macro", "micro"] = "macro"


class CoverageStats(BaseModel):
    rsrp_above_minus70_pct: float
    rsrp_above_minus85_pct: float
    rsrp_above_minus100_pct: float
    avg_sinr_db: float
    median_rsrp_dbm: float


class RFComputeResponse(BaseModel):
    status: str
    point_count: int
    heatmap: dict
    coverage_stats: CoverageStats


class OptimizationRequest(BaseModel):
    project_id: str
    gnodeb_plans: list[GNodeBInput]
    bbox: BoundingBox
    resolution_m: float = Field(default=100.0, gt=1.0)
    iterations: int = Field(default=16, ge=4, le=80)
    use_hybrid: bool = False


class OptimizationResponse(BaseModel):
    status: str
    project_id: str
    optimized_layout: list[dict]
    kpi_results: dict
    heatmap: dict


class TemporalSimulationRequest(BaseModel):
    project_id: str
    gnodeb_plans: list[GNodeBInput]
    bbox: BoundingBox
    steps: int = Field(default=12, ge=2, le=200)
    resolution_m: float = Field(default=120.0, gt=1.0)
    ue_count: int = Field(default=200, ge=10, le=5000)
    mobility_model: Literal["random_waypoint", "grid"] = "random_waypoint"
    scenario_name: str = "Scenario A: baseline"
    calibration: dict | None = None
    environment: Literal["urban", "dense_urban", "suburban", "rural"] = "urban"
    cell_type: Literal["macro", "micro"] = "macro"


class TemporalSimulationResponse(BaseModel):
    status: str
    project_id: str
    scenario_name: str
    steps: int
    heatmap_series: list[dict]
    ue_tracks: list[dict]
    kpi_series: list[dict]
    summary: dict
