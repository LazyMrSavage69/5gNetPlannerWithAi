from __future__ import annotations

from itertools import combinations
import os
import numpy as np
from fastapi import FastAPI, HTTPException
from minio import Minio
from pydantic import BaseModel, Field

from rf_engine.aggregator import aggregate_heatmap
from rf_engine.environment import parameters_for
from rf_engine.grid import generate_coverage_grid
from rf_engine.hybrid import hybrid_corrector
from rf_engine.optimize import bayesian_optimize_layout
from rf_engine.schemas import (
    CoverageStats,
    OptimizationRequest,
    OptimizationResponse,
    RFComputeRequest,
    RFComputeResponse,
    TemporalSimulationRequest,
    TemporalSimulationResponse,
)
from rf_engine.temporal import run_temporal_simulation

app = FastAPI(title="5G Net Planner RF Engine", version="0.1.0")
ENVIRONMENT_STATE: dict[str, dict] = {}


class InternalModelReloadRequest(BaseModel):
    bucket: str = Field(default="model-weights")
    object_name: str
    metadata_object_name: str | None = None


def _interference_matrix(gnodeb_plans: list[dict]) -> dict:
    if len(gnodeb_plans) < 2:
        return {"cells": [str(item.get("id")) for item in gnodeb_plans], "matrix": []}

    cells = [str(item.get("id")) for item in gnodeb_plans]
    coords = np.asarray([[float(item["lat"]), float(item["lon"])] for item in gnodeb_plans], dtype=float)
    power = np.asarray([float(item.get("tx_power_dbm", 46.0)) for item in gnodeb_plans], dtype=float)

    matrix = np.zeros((len(cells), len(cells)), dtype=float)
    for i, j in combinations(range(len(cells)), 2):
        dlat = np.radians(coords[i, 0] - coords[j, 0])
        dlon = np.radians(coords[i, 1] - coords[j, 1])
        a = np.sin(dlat / 2) ** 2 + np.cos(np.radians(coords[i, 0])) * np.cos(np.radians(coords[j, 0])) * np.sin(
            dlon / 2
        ) ** 2
        c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))
        dist_m = max(6_371_000.0 * c, 10.0)
        coupling = max(0.0, (power[i] + power[j]) / 2.0 - (32.4 + 20.0 * np.log10(dist_m) + 20.0 * np.log10(3.5)))
        matrix[i, j] = coupling
        matrix[j, i] = coupling

    return {"cells": cells, "matrix": matrix.round(3).tolist(), "max_interference_ratio": float(np.max(matrix))}


def _minio_client() -> Minio:
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


@app.on_event("startup")
async def startup_load_hybrid_model() -> None:
    try:
        loaded = hybrid_corrector.load_latest_from_minio(_minio_client())
        print(f"[hybrid] autoload latest model: {loaded}")
    except Exception as exc:  # noqa: BLE001
        print(f"[hybrid] autoload skipped: {exc}")
        try:
            loaded_json = hybrid_corrector.load_json_from_minio(
                _minio_client(),
                model_object_name="hybrid_latest.json",
                metadata_object_name="hybrid_latest.meta.json",
            )
            print(f"[hybrid] fallback json autoload: {loaded_json}")
        except Exception as inner_exc:  # noqa: BLE001
            print(f"[hybrid] json autoload skipped: {inner_exc}")


@app.get("/rf/health")
async def rf_health() -> dict:
    return {"status": "ok", "model": "3GPP TR 38.901"}


@app.post("/rf/simulate")
async def rf_simulate(payload: RFComputeRequest) -> dict:
    if not payload.gnodeb_plans:
        raise HTTPException(status_code=422, detail="gnodeb_plans is required and must contain at least one gNB")

    env_params = parameters_for(payload.environment, payload.cell_type)
    gnodeb = [
        {
            **item.model_dump(),
            "scenario": item.scenario if item.scenario else env_params.scenario,
            "environment": payload.environment,
            "cell_type": payload.cell_type,
            "path_loss_exponent": item.path_loss_exponent or env_params.path_loss_exponent,
            "shadow_std_db": item.shadow_std_db or env_params.shadow_std_db,
            "reference_distance_m": item.reference_distance_m or env_params.reference_distance_m,
        }
        for item in payload.gnodeb_plans
    ]
    resolution_m = payload.resolution_m if payload.resolution_m is not None else payload.grid_resolution_m
    grid = generate_coverage_grid(payload.bbox.model_dump(), resolution_m)
    heatmap = aggregate_heatmap(
        grid,
        gnodeb,
        use_hybrid=payload.use_hybrid,
    )

    rsrp = np.asarray(heatmap["rsrp"], dtype=float)
    sinr = np.asarray(heatmap["sinr"], dtype=float)
    handover_zone = np.asarray(heatmap.get("handover_zone", []), dtype=bool)

    shannon_bandwidth_hz = 100e6
    sinr_linear = np.maximum(10.0 ** (sinr / 10.0), 1e-6)
    throughput_mbps = float(np.mean((shannon_bandwidth_hz * np.log2(1.0 + sinr_linear)) / 1e6))

    grid_payload = [
        {
            "lat": float(point[0]),
            "lon": float(point[1]),
            "rsrp_dbm": float(rsrp[idx]),
            "rsrq_db": float(heatmap["rsrq"][idx]),
            "sinr_db": float(heatmap["sinr"][idx]),
            "serving_gnb_id": str(heatmap["best_server"][idx]),
            "handover_zone": bool(handover_zone[idx]) if handover_zone.size else False,
        }
        for idx, point in enumerate(heatmap["points"])
    ]

    return {
        "status": "ok",
        "grid": grid_payload,
        "coverage_stats": {
            "mean_rsrp": float(np.mean(rsrp)),
            "median_sinr": float(np.median(sinr)),
            "pct_above_minus80dbm": float(np.mean(rsrp > -80.0) * 100.0),
            "pct_above_minus90dbm": float(np.mean(rsrp > -90.0) * 100.0),
            "pct_above_minus100dbm": float(np.mean(rsrp > -100.0) * 100.0),
            "handover_zones": int(np.sum(handover_zone)) if handover_zone.size else 0,
            "throughput_estimate_mbps": throughput_mbps,
        },
        "interference_matrix": _interference_matrix([item.model_dump() for item in payload.gnodeb_plans]),
    }


@app.post("/rf/compute", response_model=RFComputeResponse)
async def compute_rf(payload: RFComputeRequest) -> RFComputeResponse:
    env_params = parameters_for(payload.environment, payload.cell_type)
    gnodeb = [
        {
            **item.model_dump(),
            "scenario": item.scenario if item.scenario else env_params.scenario,
            "environment": payload.environment,
            "cell_type": payload.cell_type,
            "path_loss_exponent": item.path_loss_exponent or env_params.path_loss_exponent,
            "shadow_std_db": item.shadow_std_db or env_params.shadow_std_db,
            "reference_distance_m": item.reference_distance_m or env_params.reference_distance_m,
        }
        for item in payload.gnodeb_plans
    ]
    resolution_m = payload.resolution_m if payload.resolution_m is not None else payload.grid_resolution_m
    grid = generate_coverage_grid(payload.bbox.model_dump(), resolution_m)
    heatmap = aggregate_heatmap(
        grid,
        gnodeb,
        use_hybrid=payload.use_hybrid,
    )

    rsrp = np.asarray(heatmap["rsrp"], dtype=float)
    sinr = np.asarray(heatmap["sinr"], dtype=float)
    stats = CoverageStats(
        rsrp_above_minus70_pct=float(np.mean(rsrp > -70.0) * 100.0),
        rsrp_above_minus85_pct=float(np.mean(rsrp > -85.0) * 100.0),
        rsrp_above_minus100_pct=float(np.mean(rsrp > -100.0) * 100.0),
        avg_sinr_db=float(np.mean(sinr)),
        median_rsrp_dbm=float(np.median(rsrp)),
    )

    return RFComputeResponse(
        status="ok",
        point_count=int(grid.shape[0]),
        heatmap=heatmap,
        coverage_stats=stats,
    )


@app.post("/rf/optimize", response_model=OptimizationResponse)
async def optimize_rf(payload: OptimizationRequest) -> OptimizationResponse:
    result = bayesian_optimize_layout(
        project_id=payload.project_id,
        base_layout=[item.model_dump() for item in payload.gnodeb_plans],
        bbox=payload.bbox.model_dump(),
        resolution_m=payload.resolution_m,
        iterations=payload.iterations,
        use_hybrid=payload.use_hybrid,
    )
    return OptimizationResponse(status="ok", **result)


@app.post("/rf/simulate-temporal", response_model=TemporalSimulationResponse)
async def simulate_temporal(payload: TemporalSimulationRequest) -> TemporalSimulationResponse:
    result = run_temporal_simulation(
        project_id=payload.project_id,
        scenario_name=payload.scenario_name,
        gnodeb_list=[item.model_dump() for item in payload.gnodeb_plans],
        bbox=payload.bbox.model_dump(),
        steps=payload.steps,
        resolution_m=payload.resolution_m,
        ue_count=payload.ue_count,
        mobility_model=payload.mobility_model,
        calibration=payload.calibration,
        environment=payload.environment,
        cell_type=payload.cell_type,
    )
    return TemporalSimulationResponse(**result)


class EnvironmentConfigRequest(BaseModel):
    environment: str
    cell_type: str
    scenario_id: str


@app.post("/rf/environment")
async def configure_environment(payload: EnvironmentConfigRequest) -> dict:
    params = parameters_for(payload.environment, payload.cell_type)
    ENVIRONMENT_STATE[payload.scenario_id] = {
        "environment": payload.environment,
        "cell_type": payload.cell_type,
        "parameters": {
            "path_loss_exponent": params.path_loss_exponent,
            "shadow_std_db": params.shadow_std_db,
            "reference_distance_m": params.reference_distance_m,
            "scenario": params.scenario,
        },
    }
    return {
        "status": "ok",
        "scenario_id": payload.scenario_id,
        "environment": payload.environment,
        "cell_type": payload.cell_type,
        "parameters": ENVIRONMENT_STATE[payload.scenario_id]["parameters"],
    }


@app.get("/rf/hybrid/status")
async def hybrid_status() -> dict:
    return {
        "ready": hybrid_corrector.ready,
    }


@app.post("/rf/hybrid/train")
async def train_hybrid(payload: dict) -> dict:
    dataset_path = str(payload.get("dataset_path", "")).strip()
    if not dataset_path:
        return {"status": "error", "message": "dataset_path is required"}
    output_dir = str(payload.get("output_dir", "artifacts"))
    metrics = hybrid_corrector.train(dataset_path=dataset_path, output_dir=output_dir)
    object_name = hybrid_corrector.save_to_minio(_minio_client())
    print("[hybrid] physics-only metrics:", metrics.get("physics_metrics"))
    print("[hybrid] hybrid metrics:", metrics.get("hybrid_metrics"))
    return {"status": "ok", "metrics": metrics, "model_object": object_name}


@app.post("/internal/model/reload")
async def internal_model_reload(payload: InternalModelReloadRequest) -> dict:
    client = _minio_client()
    loaded = hybrid_corrector.load_json_from_minio(
        client=client,
        model_object_name=payload.object_name,
        metadata_object_name=payload.metadata_object_name,
    )
    return {"status": "ok", "loaded": bool(loaded), "ready": hybrid_corrector.ready}
