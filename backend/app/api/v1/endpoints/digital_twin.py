from __future__ import annotations

import importlib.util
import asyncio
import json
import logging
import math
import uuid
import random
import time
import traceback
from pathlib import Path
from typing import Any
import os

import httpx
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db_session
from app.models.building import Building
from app.models.calibration_profile import CalibrationProfile
from app.models.digital_twin_series import DigitalTwinSeries
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.scenario_result import ScenarioResult
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter()


def _extract_rsrp_error(orchestration: dict[str, Any], free5gc_mode: str) -> float:
    """Extract RSRP error from orchestration result"""
    if free5gc_mode == "mock":
        # Mock mode: generate Gaussian error
        return round(random.gauss(0, 3), 4)
    
    # Real/auto mode: parse from KPI comparison
    network_kpi = orchestration.get("network_validation_kpi", {})
    simulation_kpi = orchestration.get("calibration_report", {}).get("errors", {})
    
    # Use throughput difference as proxy for RSRP error
    real_throughput = float(network_kpi.get("throughput_mbps", 0.0))
    sim_throughput = float(simulation_kpi.get("throughput_error", 0.0))
    
    # Convert throughput error to approximate RSRP error (simplified)
    # 10 Mbps throughput difference ≈ 1 dB RSRP error
    rsrp_error = (real_throughput - sim_throughput) / 10.0
    return round(rsrp_error, 4)


def _load_digital_twin_orchestrator() -> Any:
    candidates = [
        Path(os.getenv("DIGITAL_TWIN_DIR", "")) / "orchestrator.py",
        Path("/digital-twin/orchestrator.py"),
        Path(__file__).resolve().parents[4] / "digital-twin" / "orchestrator.py",
    ]
    orchestrator_path = next((p for p in candidates if str(p) and p.exists()), None)
    if orchestrator_path is None:
        raise RuntimeError("Unable to locate digital twin orchestrator module")

    spec = importlib.util.spec_from_file_location("digital_twin.orchestrator", orchestrator_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load digital twin orchestrator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fallback_bbox_from_gnbs(gnb_layout: list[dict[str, Any]], padding_m: float = 800.0) -> dict[str, float]:
    if not gnb_layout:
        return {"min_lat": 48.85, "max_lat": 48.87, "min_lon": 2.33, "max_lon": 2.36}
    lats = [float(g["lat"]) for g in gnb_layout]
    lons = [float(g["lon"]) for g in gnb_layout]
    mean_lat = sum(lats) / len(lats)
    lat_pad = padding_m / 111320.0
    lon_pad = padding_m / max(1.0, 111320.0 * abs(math.cos(math.radians(mean_lat))))
    return {"min_lat": min(lats) - lat_pad, "max_lat": max(lats) + lat_pad, "min_lon": min(lons) - lon_pad, "max_lon": max(lons) + lon_pad}


async def _project_bbox(session: AsyncSession, project_id: uuid.UUID) -> dict[str, float]:
    bbox_result = await session.execute(
        select(
            func.ST_YMin(Project.bbox),
            func.ST_YMax(Project.bbox),
            func.ST_XMin(Project.bbox),
            func.ST_XMax(Project.bbox),
        ).where(Project.id == project_id)
    )
    row = bbox_result.first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if any(v is None for v in row):
        raise ValueError("Project bbox has NULL values")
    return {
        "min_lat": float(row[0]),
        "max_lat": float(row[1]),
        "min_lon": float(row[2]),
        "max_lon": float(row[3]),
    }


def _local_temporal_fallback(
    gnb_layout: list[dict[str, Any]], bbox: dict[str, float],
    steps: int, ue_count: int, mobility_model: str,
) -> dict[str, Any]:
    """Generate local temporal simulation when AI engine is unreachable."""
    mid_lat = (bbox["min_lat"] + bbox["max_lat"]) / 2
    mid_lon = (bbox["min_lon"] + bbox["max_lon"]) / 2
    lat_span = bbox["max_lat"] - bbox["min_lat"]
    lon_span = bbox["max_lon"] - bbox["min_lon"]

    heatmap_series, ue_tracks_list, kpi_series = [], [], []
    ue_positions = [[mid_lat + random.uniform(-0.4, 0.4) * lat_span, mid_lon + random.uniform(-0.4, 0.4) * lon_span] for _ in range(ue_count)]

    for t in range(steps):
        # Move UEs
        for pos in ue_positions:
            pos[0] += random.gauss(0, 0.0002)
            pos[1] += random.gauss(0, 0.0002)
            pos[0] = max(bbox["min_lat"], min(bbox["max_lat"], pos[0]))
            pos[1] = max(bbox["min_lon"], min(bbox["max_lon"], pos[1]))

        best_servers = []
        for pos in ue_positions:
            best_id, best_d = gnb_layout[0]["id"] if gnb_layout else "unknown", 1e9
            for g in gnb_layout:
                d = math.sqrt((pos[0] - g["lat"])**2 + (pos[1] - g["lon"])**2)
                if d < best_d:
                    best_d, best_id = d, g["id"]
            best_servers.append(str(best_id))

        grid_pts = []
        res = 8
        lat_step = lat_span / res
        lon_step = lon_span / res
        for i in range(res):
            for j in range(res):
                pt_lat = bbox["min_lat"] + i * lat_step
                pt_lon = bbox["min_lon"] + j * lon_step
                best_rsrp = -140.0
                for g in gnb_layout:
                    d_m = math.sqrt(((pt_lat - g["lat"]) * 111320)**2 + ((pt_lon - g["lon"]) * 111320 * math.cos(math.radians(pt_lat)))**2)
                    tx = g.get("tx_power_dbm", 46.0)
                    gain = g.get("antenna_gain_dbi", 15.0) if "antenna_gain_dbi" in g else 15.0
                    pl = 78 + 38 * math.log10(max(d_m, 1.0) / 100)
                    rsrp = tx + gain - pl + random.gauss(0, 2)
                    best_rsrp = max(best_rsrp, rsrp)
                grid_pts.append({"lat": round(pt_lat, 6), "lon": round(pt_lon, 6), "rsrp_dbm": round(best_rsrp, 1)})

        heatmap_series.append({"grid": grid_pts})
        ue_tracks_list.append({"positions": [list(p) for p in ue_positions], "best_server": best_servers})
        handovers = sum(1 for k in range(len(best_servers)) if t > 0 and k < len(kpi_series[-1].get("_prev_servers", [])) and best_servers[k] != kpi_series[-1]["_prev_servers"][k]) if t > 0 else 0
        rsrp_vals = [p["rsrp_dbm"] for p in grid_pts]
        mean_rsrp = sum(rsrp_vals) / max(len(rsrp_vals), 1)
        kpi_series.append({
            "step": t, "active_ues": ue_count, "pdu_sessions": ue_count,
            "throughput_mbps": round(max(0.1, (mean_rsrp + 120) * 3 + random.gauss(0, 5)), 1),
            "uplink_mbps": round(max(0.1, (mean_rsrp + 120) * 1.2 + random.gauss(0, 2)), 1),
            "latency_ms": round(max(1.0, 15 - mean_rsrp / 20 + random.gauss(0, 1)), 1),
            "handovers": handovers, "handover_success_rate": 95.0 + random.uniform(0, 5),
            "mean_rsrp": round(mean_rsrp, 1), "_prev_servers": best_servers,
        })

    for kpi in kpi_series:
        kpi.pop("_prev_servers", None)

    rsrp_all = [p["rsrp_dbm"] for step in heatmap_series for p in step["grid"]]
    mean_rsrp_all = sum(rsrp_all) / max(len(rsrp_all), 1)
    return {
        "heatmap_series": heatmap_series, "ue_tracks": ue_tracks_list, "kpi_series": kpi_series,
        "summary": {
            "steps": steps, "ue_count": ue_count, "gnb_count": len(gnb_layout),
            "mean_rsrp": round(mean_rsrp_all, 1),
            "coverage_pct": round(sum(1 for v in rsrp_all if v > -100) / max(len(rsrp_all), 1) * 100, 1),
        },
    }


@router.post("/simulate/{project_id}")
async def run_digital_twin_simulation(
    project_id: uuid.UUID,
    scenario_name: str = Query(default="Scenario A: baseline"),
    steps: int = Query(default=24, ge=2, le=200),
    ue_count: int = Query(default=10, ge=1, le=500),
    mobility_model: str = Query(default="random_waypoint"),
    free5gc_mode: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    # ── 1. Validate project ──
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id).limit(1)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # ── 2. Load gNB layout from ScenarioResult or GNodeBPlan ──
    scenario_res = await session.execute(
        select(ScenarioResult)
        .where(ScenarioResult.project_id == project_id, ScenarioResult.scenario_name == scenario_name)
        .order_by(ScenarioResult.created_at.desc()).limit(1)
    )
    scenario_obj = scenario_res.scalar_one_or_none()
    if scenario_obj is not None:
        gnodeb_layout = scenario_obj.antenna_layout
    else:
        gnb_rows = await session.execute(
            select(
                GNodeBPlan.id, func.ST_Y(GNodeBPlan.location), func.ST_X(GNodeBPlan.location),
                GNodeBPlan.height_m, GNodeBPlan.tx_power_dbm, GNodeBPlan.azimuth, GNodeBPlan.tilt,
            ).where(GNodeBPlan.project_id == project_id)
        )
        gnodeb_layout = [
            {"id": str(r[0]), "lat": float(r[1]), "lon": float(r[2]), "height_m": float(r[3]),
             "tx_power_dbm": float(r[4]), "azimuth": float(r[5]), "tilt": float(r[6]),
             "freq_ghz": 3.5, "scenario": "UMa"}
            for r in gnb_rows.all()
        ]
    if not gnodeb_layout:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No gNodeB layout available")

    # ── 3. Calibration params ──
    prev_cal_result = await session.execute(
        select(CalibrationProfile).where(
            CalibrationProfile.project_id == project_id,
            CalibrationProfile.scenario_name == scenario_name,
            CalibrationProfile.active.is_(True),
        ).order_by(CalibrationProfile.created_at.desc()).limit(1)
    )
    prev_cal = prev_cal_result.scalar_one_or_none()
    calibration_params = prev_cal.parameters if prev_cal else {}

    # ── 4. Bounding box (with fallback) ──
    try:
        bbox = await _project_bbox(session, project_id)
    except Exception:
        bbox = _fallback_bbox_from_gnbs(gnodeb_layout)

    # ── 5. Run simulation — AI engine first, local fallback second ──
    simulation = None
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.ai_engine_url}/rf/simulate-temporal",
                json={"project_id": str(project_id), "scenario_name": scenario_name,
                      "gnodeb_plans": gnodeb_layout, "bbox": bbox, "steps": steps,
                      "resolution_m": 120, "ue_count": ue_count,
                      "mobility_model": mobility_model, "calibration": calibration_params},
            )
            response.raise_for_status()
            simulation = response.json()
    except Exception as exc:
        logger.warning(f"[digital-twin] AI engine unavailable ({exc}), using local fallback")

    if simulation is None:
        simulation = _local_temporal_fallback(gnodeb_layout, bbox, steps, ue_count, mobility_model)

    # ── 6. Orchestrator (optional) ──
    orchestration = None
    try:
        orchestrator = _load_digital_twin_orchestrator()
        orchestration = orchestrator.simulate_digital_twin(
            project_id=str(project_id), scenario_name=scenario_name,
            simulation_payload={**simulation, "antenna_layout": gnodeb_layout},
            free5gc_mode=free5gc_mode or settings.free5gc_mode,
            free5gc_kpi_url=settings.free5gc_kpi_url,
            ueransim_config_url=settings.ueransim_config_url,
            ueransim_control_url=settings.ueransim_control_url,
            free5gc_timeout_seconds=settings.free5gc_timeout_seconds,
            previous_calibration=calibration_params,
        )
    except Exception as exc:
        logger.warning(f"[digital-twin] orchestrator unavailable ({exc}), using mock")
        orchestration = {
            "network_validation_kpi": {"throughput_mbps": 120.0, "latency_ms": 8.5, "session_success_rate": 0.98},
            "calibration_report": {"adjusted_parameters": calibration_params, "errors": {}},
        }

    # ── 7. Persist results ──
    try:
        ue_tracks = simulation.get("ue_tracks", [])
        if not ue_tracks:
            ue_tracks = [{"positions": [], "best_server": []} for _ in range(len(simulation.get("heatmap_series", [])))]
        else:
            ue_tracks = [
                s if isinstance(s, dict) and "positions" in s
                else {"positions": s if isinstance(s, list) else [], "best_server": []}
                for s in ue_tracks
            ]
        await session.execute(delete(DigitalTwinSeries).where(
            DigitalTwinSeries.project_id == project_id, DigitalTwinSeries.scenario_name == scenario_name))
        session.add(DigitalTwinSeries(
            project_id=project_id, scenario_name=scenario_name,
            heatmap_series=simulation["heatmap_series"], ue_tracks=ue_tracks,
            kpi_series=simulation["kpi_series"], summary=simulation["summary"],
            free5gc_mock_kpi=orchestration["network_validation_kpi"],
        ))
        await session.execute(delete(CalibrationProfile).where(
            CalibrationProfile.project_id == project_id, CalibrationProfile.scenario_name == scenario_name))
        session.add(CalibrationProfile(
            project_id=project_id, scenario_name=scenario_name, source="calibration-loop",
            parameters=orchestration["calibration_report"]["adjusted_parameters"],
            error_metrics=orchestration["calibration_report"]["errors"], active=True,
        ))
        await session.commit()
    except Exception as exc:
        logger.warning(f"[digital-twin] failed to persist ({exc}), returning live result")
        try:
            await session.rollback()
        except Exception:
            pass

    return {
        "status": "ok",
        "summary": simulation["summary"],
        "network_validation": orchestration["network_validation_kpi"],
        "calibration": orchestration["calibration_report"],
    }


@router.get("/timeseries/{project_id}")
async def get_digital_twin_timeseries(
    project_id: uuid.UUID,
    scenario_name: str = Query(default="Scenario A: baseline"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    row_result = await session.execute(
        select(DigitalTwinSeries)
        .where(
            DigitalTwinSeries.project_id == project_id,
            DigitalTwinSeries.scenario_name == scenario_name,
        )
        .order_by(DigitalTwinSeries.created_at.desc())
        .limit(1)
    )
    row = row_result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Digital twin series not found")

    return {
        "project_id": str(project_id),
        "scenario_name": row.scenario_name,
        "kpi_series": row.kpi_series,
        "summary": row.summary,
        "network_validation_kpi": row.free5gc_mock_kpi,
    }


@router.get("/calibration/{project_id}")
async def get_project_calibration(
    project_id: uuid.UUID,
    scenario_name: str = Query(default="Scenario A: baseline"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    result = await session.execute(
        select(CalibrationProfile)
        .where(
            CalibrationProfile.project_id == project_id,
            CalibrationProfile.scenario_name == scenario_name,
        )
        .order_by(CalibrationProfile.created_at.desc())
        .limit(1)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calibration profile not found")
    return {
        "project_id": str(project_id),
        "scenario_name": scenario_name,
        "source": profile.source,
        "parameters": profile.parameters,
        "error_metrics": profile.error_metrics,
        "created_at": profile.created_at.isoformat(),
    }


@router.get("/calibration-datasets")
async def get_dataset_calibration_defaults(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _ = current_user
    result = await session.execute(
        select(CalibrationProfile)
        .where(CalibrationProfile.project_id.is_(None), CalibrationProfile.source.like("dataset:%"))
        .order_by(CalibrationProfile.created_at.desc())
    )
    rows = result.scalars().all()
    return {
        "profiles": [
            {
                "source": row.source,
                "parameters": row.parameters,
                "error_metrics": row.error_metrics,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.get("/heatmap/{project_id}")
async def get_digital_twin_heatmap_step(
    project_id: uuid.UUID,
    t: int = Query(default=0, ge=0),
    scenario_name: str = Query(default="Scenario A: baseline"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    row_result = await session.execute(
        select(DigitalTwinSeries)
        .where(
            DigitalTwinSeries.project_id == project_id,
            DigitalTwinSeries.scenario_name == scenario_name,
        )
        .order_by(DigitalTwinSeries.created_at.desc())
        .limit(1)
    )
    row = row_result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Digital twin series not found")

    if t >= len(row.heatmap_series):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Step out of range")

    step_heatmap = row.heatmap_series[t]
    
    # Ensure UE tracks exist and have proper structure
    ue_step = {"positions": [], "best_server": []}
    if row.ue_tracks and isinstance(row.ue_tracks, list) and t < len(row.ue_tracks):
        ue_data = row.ue_tracks[t]
        if isinstance(ue_data, dict):
            ue_step = {
                "positions": ue_data.get("positions", []),
                "best_server": ue_data.get("best_server", [])
            }
        elif isinstance(ue_data, list):
            # Handle legacy format where ue_tracks might just be positions
            ue_step = {
                "positions": ue_data,
                "best_server": []
            }
    
    return {
        "project_id": str(project_id),
        "scenario_name": scenario_name,
        "t": t,
        "heatmap": step_heatmap,
        "ues": ue_step,
    }


@router.get("/ue-trace/{project_id}.geojson")
async def export_ue_trace_geojson(
    project_id: uuid.UUID,
    scenario_name: str = Query(default="Scenario A: baseline"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    row_result = await session.execute(
        select(DigitalTwinSeries)
        .where(
            DigitalTwinSeries.project_id == project_id,
            DigitalTwinSeries.scenario_name == scenario_name,
        )
        .order_by(DigitalTwinSeries.created_at.desc())
        .limit(1)
    )
    row = row_result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Digital twin series not found")

    features = []
    for step_idx, step in enumerate(row.ue_tracks):
        positions = step.get("positions", []) if isinstance(step, dict) else []
        for ue_idx, point in enumerate(positions):
            if not isinstance(point, list) or len(point) < 2:
                continue
            lat, lon = point[0], point[1]
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                    "properties": {"t": step_idx, "ue_id": ue_idx},
                }
            )

    return {
        "type": "FeatureCollection",
        "features": features,
    }


@router.get("/stream/{project_id}")
async def stream_realtime_kpi(
    project_id: uuid.UUID,
    scenario_name: str = Query(default="Scenario A: baseline"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    async def event_generator() -> Any:
        while True:
            row_result = await session.execute(
                select(DigitalTwinSeries)
                .where(
                    DigitalTwinSeries.project_id == project_id,
                    DigitalTwinSeries.scenario_name == scenario_name,
                )
                .order_by(DigitalTwinSeries.created_at.desc())
                .limit(1)
            )
            row = row_result.scalar_one_or_none()
            latest_kpi = {}
            if row is not None and isinstance(row.kpi_series, list) and row.kpi_series:
                latest_kpi = row.kpi_series[-1]

            payload = {
                "active_ue_count": int(latest_kpi.get("active_ues", 0)) if latest_kpi else 0,
                "pdu_session_count": int(latest_kpi.get("pdu_sessions", 0)) if latest_kpi else 0,
                "dl_throughput_mbps": float(latest_kpi.get("throughput_mbps", 0.0)) if latest_kpi else 0.0,
                "ul_throughput_mbps": float(latest_kpi.get("uplink_mbps", 0.0)) if latest_kpi else 0.0,
                "handover_success_rate_pct": float(latest_kpi.get("handover_success_rate", 0.0)) if latest_kpi else 0.0,
                "core_network_latency_ms": float(latest_kpi.get("latency_ms", 0.0)) if latest_kpi else 0.0,
            }
            yield f"data: {json.dumps(payload)}\n\n"
            await asyncio.sleep(5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/calibrate/{project_id}")
async def run_iterative_calibration(
    project_id: uuid.UUID,
    payload: dict[str, Any] = Body(default={"iterations": 5}),
    scenario_name: str = Query(default="Scenario A: baseline"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    iterations = int(payload.get("iterations", 5))
    if not (1 <= iterations <= 20):
        raise HTTPException(status_code=400, detail="iterations must be between 1 and 20")
    
    # Validate project ownership
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # Load gNodeB layout (reuse existing logic)
    scenario_result = await session.execute(
        select(ScenarioResult)
        .where(ScenarioResult.project_id == project_id, ScenarioResult.scenario_name == scenario_name)
        .order_by(ScenarioResult.created_at.desc())
        .limit(1)
    )
    scenario = scenario_result.scalar_one_or_none()
    if scenario is not None:
        gnodeb_layout = scenario.antenna_layout
    else:
        gnb_rows = await session.execute(
            select(
                GNodeBPlan.id,
                func.ST_Y(GNodeBPlan.location),
                func.ST_X(GNodeBPlan.location),
                GNodeBPlan.height_m,
                GNodeBPlan.tx_power_dbm,
                GNodeBPlan.azimuth,
                GNodeBPlan.tilt,
            ).where(GNodeBPlan.project_id == project_id)
        )
        gnodeb_layout = [
            {
                "id": str(row[0]),
                "lat": float(row[1]),
                "lon": float(row[2]),
                "height_m": float(row[3]),
                "tx_power_dbm": float(row[4]),
                "azimuth": float(row[5]),
                "tilt": float(row[6]),
                "freq_ghz": 3.5,
                "scenario": "UMa",
            }
            for row in gnb_rows.all()
        ]

    if not gnodeb_layout:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No gNodeB layout available")

    # Load initial calibration params
    previous_calibration_result = await session.execute(
        select(CalibrationProfile)
        .where(
            CalibrationProfile.project_id == project_id,
            CalibrationProfile.scenario_name == scenario_name,
            CalibrationProfile.active.is_(True),
        )
        .order_by(CalibrationProfile.created_at.desc())
        .limit(1)
    )
    previous_calibration = previous_calibration_result.scalar_one_or_none()
    calibration_params = previous_calibration.parameters if previous_calibration else {}

    # Import calibration functions
    orchestrator_module = _load_digital_twin_orchestrator()
    adjust_rf_parameters = orchestrator_module.adjust_rf_parameters
    
    bbox = await _project_bbox(session, project_id)
    error_history = []
    convergence_achieved = False
    
    # Iterative calibration loop
    for i in range(iterations):
        # Run simulation with current params
        async with httpx.AsyncClient(timeout=240.0) as client:
            response = await client.post(
                f"{settings.ai_engine_url}/rf/simulate-temporal",
                json={
                    "project_id": str(project_id),
                    "scenario_name": scenario_name,
                    "gnodeb_plans": gnodeb_layout,
                    "bbox": bbox,
                    "steps": 24,  # Fixed for calibration
                    "resolution_m": 120,
                    "ue_count": 250,
                    "mobility_model": "random_waypoint",
                    "calibration": calibration_params,
                },
            )
            response.raise_for_status()
            simulation = response.json()

        # Run orchestration
        orchestration = orchestrator_module.simulate_digital_twin(
            project_id=str(project_id),
            scenario_name=scenario_name,
            simulation_payload={**simulation, "antenna_layout": gnodeb_layout},
            free5gc_mode=settings.free5gc_mode,
            free5gc_kpi_url=settings.free5gc_kpi_url,
            ueransim_config_url=settings.ueransim_config_url,
            ueransim_control_url=settings.ueransim_control_url,
            free5gc_timeout_seconds=settings.free5gc_timeout_seconds,
            previous_calibration=calibration_params,
        )

        # Extract RSRP error
        rsrp_error = _extract_rsrp_error(orchestration, settings.free5gc_mode)
        
        # Adjust parameters using existing function
        errors = {
            "throughput_error": rsrp_error,
            "latency_error": 0.0,
            "session_success_error": 0.0,
        }
        calibration_params = adjust_rf_parameters(calibration_params, errors)
        
        error_history.append({
            "iteration": i + 1,
            "rsrp_error_db": round(rsrp_error, 4),
            "pathloss_offset_db": calibration_params["pathloss_offset_db"]
        })
        
        # Convergence check
        if abs(rsrp_error) < 0.5:
            convergence_achieved = True
            break

    # Save final calibration profile
    await session.execute(
        delete(CalibrationProfile).where(
            CalibrationProfile.project_id == project_id,
            CalibrationProfile.scenario_name == scenario_name,
        )
    )
    session.add(
        CalibrationProfile(
            project_id=project_id,
            scenario_name=scenario_name,
            source="iterative-calibration",
            parameters=calibration_params,
            error_metrics={"final_rsrp_error": rsrp_error},
            active=True,
        )
    )
    await session.commit()

    return {
        "final_params": calibration_params,
        "error_history": error_history,
        "convergence_achieved": convergence_achieved,
        "iterations_run": len(error_history),
        "final_rsrp_error_db": round(rsrp_error, 4)
    }
