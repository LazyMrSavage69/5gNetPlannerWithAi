from fastapi import APIRouter, Request, HTTPException, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, func, delete
import httpx
from geoalchemy2 import WKTElement
from celery.result import AsyncResult
from app.db.session import get_db_session
from pydantic import BaseModel, Field
import asyncio
import math
import json
import traceback
import logging
import time
import uuid
from typing import Any
from concurrent.futures import ThreadPoolExecutor
from app.models.gnodeb_plan import GNodeBPlan

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.coverage_heatmap import CoverageHeatmap, CoverageMetricType
from app.models.project import Project
from app.models.rf_simulation_run import RFSimulationRun
from app.models.user import User
from app.tasks.rf_tasks import run_rf_simulation_task
from celery_app import celery_app

logger = logging.getLogger(__name__)
router = APIRouter()

_executor = ThreadPoolExecutor(max_workers=4)

ENV_PARAMS = {
    "rural":       {"exponent": 3.5, "d0": 100},
    "suburban":    {"exponent": 3.8, "d0": 100},
    "urban":       {"exponent": 4.0, "d0": 100},
    "dense_urban": {"exponent": 4.2, "d0": 50},
}


class RFSimulationRequest(BaseModel):
    project_id: uuid.UUID
    gnb_ids: list[uuid.UUID] | None = None
    use_hybrid: bool = False
    environment: str = Field(default="urban")
    cell_type: str = Field(default="macro")
    threshold_dbm: float = Field(default=-80.0, ge=-140.0, le=-40.0)
    resolution_m: float = Field(default=60.0, ge=10.0, le=250.0)
    async_mode: bool = False


class PlacementOptimizationRequest(BaseModel):
    project_id: uuid.UUID
    coverage_target_pct: float = Field(default=95.0, ge=60.0, le=100.0)
    max_gnb_count: int = Field(default=12, ge=1, le=64)
    bounding_box: dict[str, float] | None = None
    threshold_dbm: float = Field(default=-80.0, ge=-140.0, le=-40.0)
    resolution_m: float = Field(default=90.0, ge=20.0, le=250.0)


def _freq_ghz_from_band(band: str | None) -> float:
    mapping = {
        "n1": 2.1,
        "n3": 1.8,
        "n28": 0.7,
        "n78": 3.5,
        "n258": 26.0,
        "n260": 39.0,
    }
    return float(mapping.get((band or "n78").lower(), 3.5))


def _scenario_from_environment(environment: str, cell_type: str) -> str:
    env = (environment or "urban").strip().lower()
    cell = (cell_type or "macro").strip().lower()
    if env == "dense_urban":
        return "UMi"
    if env == "urban" and cell == "micro":
        return "UMi"
    if env in {"suburban", "rural"}:
        return env.title()
    return "UMa"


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


def _fallback_bbox_from_gnbs(gnb_layout: list[dict[str, Any]], padding_m: float = 800.0) -> dict[str, float]:
    if not gnb_layout:
        raise ValueError("Cannot derive bbox without gNodeBs")

    lats = [float(item["lat"]) for item in gnb_layout]
    lons = [float(item["lon"]) for item in gnb_layout]
    mean_lat = sum(lats) / len(lats)
    lat_pad = padding_m / 111320.0
    lon_pad = padding_m / max(1.0, 111320.0 * abs(math.cos(math.radians(mean_lat))))
    return {
        "min_lat": min(lats) - lat_pad,
        "max_lat": max(lats) + lat_pad,
        "min_lon": min(lons) - lon_pad,
        "max_lon": max(lons) + lon_pad,
    }


async def _load_project_gnbs(
    session: AsyncSession,
    project_id: uuid.UUID,
    gnb_ids: list[uuid.UUID] | None,
    environment: str,
    cell_type: str,
) -> list[dict[str, Any]]:
    stmt = select(
        GNodeBPlan.id,
        func.ST_Y(GNodeBPlan.location),
        func.ST_X(GNodeBPlan.location),
        GNodeBPlan.height_m,
        GNodeBPlan.tx_power_dbm,
        GNodeBPlan.antenna_gain_dbi,
        GNodeBPlan.azimuth,
        GNodeBPlan.tilt,
        GNodeBPlan.frequency_band,
    ).where(GNodeBPlan.project_id == project_id)
    if gnb_ids:
        stmt = stmt.where(GNodeBPlan.id.in_(gnb_ids))

    rows = (await session.execute(stmt)).all()
    return [
        {
            "id": str(row[0]),
            "lat": float(row[1]),
            "lon": float(row[2]),
            "height_m": float(row[3]),
            "tx_power_dbm": float(row[4]),
            "antenna_gain_dbi": float(row[5]),
            "azimuth": float(row[6]),
            "tilt": float(row[7]),
            "freq_ghz": _freq_ghz_from_band(row[8]),
            "scenario": _scenario_from_environment(environment, cell_type),
            "environment": environment,
            "cell_type": cell_type,
        }
        for row in rows
    ]


def _to_feature_collection(grid: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(point["lon"]), float(point["lat"])],
                },
                "properties": {
                    "rsrp_dbm": float(point["rsrp_dbm"]),
                    "rsrq_db": float(point["rsrq_db"]),
                    "sinr_db": float(point["sinr_db"]),
                    "serving_gnb_id": str(point["serving_gnb_id"]),
                },
            }
            for point in grid
        ],
    }


def _coverage_holes(grid: list[dict[str, Any]], threshold_dbm: float) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(point["lon"]), float(point["lat"])],
                },
                "properties": {
                    "rsrp_dbm": float(point["rsrp_dbm"]),
                    "threshold_dbm": float(threshold_dbm),
                },
            }
            for point in grid
            if float(point["rsrp_dbm"]) < float(threshold_dbm)
        ],
    }


async def _simulate_and_store(
    session: AsyncSession,
    project_id: uuid.UUID,
    gnb_layout: list[dict[str, Any]],
    use_hybrid: bool,
    environment: str,
    cell_type: str,
    threshold_dbm: float,
    resolution_m: float,
) -> dict[str, Any]:
    import math
    import traceback

    try:
        bbox = await _project_bbox(session, project_id)
    except Exception as exc:
        logger.warning(f"[simulate] project bbox unavailable ({exc}), deriving bbox from gNB layout")
        bbox = _fallback_bbox_from_gnbs(gnb_layout)
    logger.info(f"[simulate] bbox={bbox} gnbs={len(gnb_layout)} resolution={resolution_m}m")

    payload: dict[str, Any] | None = None

    # ---------- try AI engine first ----------
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.ai_engine_url}/rf/simulate",
                json={
                    "project_id": str(project_id),
                    "gnodeb_plans": gnb_layout,
                    "bbox": bbox,
                    "resolution_m": resolution_m,
                    "use_hybrid": use_hybrid,
                    "environment": environment,
                    "cell_type": cell_type,
                },
            )
            if response.status_code == 422:
                raise HTTPException(status_code=422, detail=response.json().get("detail", "Simulation payload invalid"))
            response.raise_for_status()
            payload = response.json()
            logger.info(f"[simulate] AI engine responded OK, grid size={len(payload.get('grid', []))}")
    except HTTPException:
        raise
    except Exception as exc:
        traceback.print_exc()
        logger.warning(f"[simulate] AI engine unreachable ({exc}), using local fallback")

    # ---------- local fallback ----------
    if payload is None:
        logger.info("[simulate] running local RF fallback")
        payload = _local_rf_fallback(gnb_layout, bbox, resolution_m, environment, cell_type)


    grid = payload["grid"]
    heatmap_geojson = _to_feature_collection(grid)
    coverage_holes_geojson = _coverage_holes(grid, threshold_dbm)
    stats = payload.get("coverage_stats", {})

    run_id = str(uuid.uuid4())
    try:
        if gnb_layout:
            multipoint_wkt = "MULTIPOINT(" + ",".join(f"({p['lon']} {p['lat']})" for p in grid) + ")"
            lead_plan_id = uuid.UUID(str(gnb_layout[0]["id"]))
            await session.execute(delete(CoverageHeatmap).where(CoverageHeatmap.plan_id == lead_plan_id))
            await session.flush()
            session.add_all(
                [
                    CoverageHeatmap(
                        plan_id=lead_plan_id,
                        metric_type=CoverageMetricType.RSRP,
                        grid=WKTElement(multipoint_wkt, srid=4326),
                        values=[float(p["rsrp_dbm"]) for p in grid],
                    ),
                    CoverageHeatmap(
                        plan_id=lead_plan_id,
                        metric_type=CoverageMetricType.RSRQ,
                        grid=WKTElement(multipoint_wkt, srid=4326),
                        values=[float(p["rsrq_db"]) for p in grid],
                    ),
                    CoverageHeatmap(
                        plan_id=lead_plan_id,
                        metric_type=CoverageMetricType.SINR,
                        grid=WKTElement(multipoint_wkt, srid=4326),
                        values=[float(p["sinr_db"]) for p in grid],
                    ),
                ]
            )

        run = RFSimulationRun(
            project_id=project_id,
            threshold_dbm=threshold_dbm,
            use_hybrid=use_hybrid,
            heatmap_geojson=heatmap_geojson,
            coverage_stats=stats,
            interference_matrix=payload.get("interference_matrix", {}),
            coverage_holes_geojson=coverage_holes_geojson,
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)
        run_id = str(run.id)
    except Exception as exc:
        await session.rollback()
        logger.warning(f"[simulate] failed to persist RF artifacts ({exc}); returning live result only")

    return {
        "status": "ok",
        "run_id": run_id,
        "heatmap_geojson": heatmap_geojson,
        "coverage_holes_geojson": coverage_holes_geojson,
        "coverage_stats": stats,
        "interference_matrix": payload.get("interference_matrix", {}),
    }


# ---- Local fallback when AI engine is unreachable ----

_ENV_PL = {
    "rural":       {"n": 3.5, "shadow": 6.0, "d0": 100},
    "suburban":    {"n": 3.8, "shadow": 7.0, "d0": 100},
    "urban":       {"n": 4.0, "shadow": 8.0, "d0": 100},
    "dense_urban": {"n": 4.2, "shadow": 10.0, "d0": 50},
}


def _local_rf_fallback(
    gnb_layout: list[dict[str, Any]],
    bbox: dict[str, float],
    resolution_m: float,
    environment: str,
    cell_type: str,
) -> dict[str, Any]:
    import math as _math
    import logging as _logging
    _log = _logging.getLogger(__name__)

    params = _ENV_PL.get(environment, _ENV_PL["urban"])
    n_exp = params["n"]
    d0 = params["d0"]

    lat_step = resolution_m / 111320.0
    mid_lat = (bbox["min_lat"] + bbox["max_lat"]) / 2.0
    lon_step = resolution_m / (111320.0 * _math.cos(_math.radians(mid_lat)))

    lats = []
    cur = bbox["min_lat"]
    while cur <= bbox["max_lat"]:
        lats.append(cur)
        cur += lat_step
    lons = []
    cur = bbox["min_lon"]
    while cur <= bbox["max_lon"]:
        lons.append(cur)
        cur += lon_step

    _log.info(f"[rf-fallback] grid={len(lats)}x{len(lons)} gnbs={len(gnb_layout)} env={environment}")

    grid_points: list[dict[str, Any]] = []
    for lat in lats:
        for lon in lons:
            best_rsrp = -200.0
            best_gnb = gnb_layout[0]["id"] if gnb_layout else "unknown"
            best_gnb_data: dict[str, Any] = gnb_layout[0] if gnb_layout else {}
            for gnb in gnb_layout:
                dlat = (lat - gnb["lat"]) * 111320.0
                dlon = (lon - gnb["lon"]) * 111320.0 * _math.cos(_math.radians(lat))
                d_m = max(_math.sqrt(dlat ** 2 + dlon ** 2), 1.0)
                freq_hz = gnb.get("freq_ghz", 3.5) * 1e9
                pl_d0 = 20 * _math.log10(4 * _math.pi * d0 * freq_hz / 3e8)
                if d_m <= d0:
                    pl = pl_d0
                else:
                    pl = pl_d0 + 10 * n_exp * _math.log10(d_m / d0)
                tx = gnb.get("tx_power_dbm", 46.0)
                gain = gnb.get("antenna_gain_dbi", 15.0)
                rsrp = tx + gain - pl
                if rsrp > best_rsrp:
                    best_rsrp = rsrp
                    best_gnb = gnb["id"]
                    best_gnb_data = gnb  # track the winning gnb properly

            sinr = max(-10.0, best_rsrp + 120.0 - 30.0)  # simplified
            # FIX: use best_gnb_data (not `gnb` which was loop-scoped and undefined when gnb_layout empty)
            rsrq = max(-20.0, best_rsrp - 10 * _math.log10(max(best_gnb_data.get("freq_ghz", 3.5) * 100, 1)))
            grid_points.append({
                "lat": lat,
                "lon": lon,
                "rsrp_dbm": round(best_rsrp, 2),
                "rsrq_db": round(rsrq, 2),
                "sinr_db": round(sinr, 2),
                "serving_gnb_id": str(best_gnb),
            })

    if not grid_points:
        _log.warning("[rf-fallback] zero grid points produced — using minimal placeholder")
        center_lat = (bbox["min_lat"] + bbox["max_lat"]) / 2.0
        center_lon = (bbox["min_lon"] + bbox["max_lon"]) / 2.0
        grid_points = [{"lat": center_lat, "lon": center_lon, "rsrp_dbm": -95.0, "rsrq_db": -10.0, "sinr_db": 8.0, "serving_gnb_id": "unknown"}]

    rsrp_vals = [p["rsrp_dbm"] for p in grid_points]
    sinr_vals = [p["sinr_db"] for p in grid_points]
    n = max(len(rsrp_vals), 1)
    mean_rsrp = sum(rsrp_vals) / n
    median_sinr = sorted(sinr_vals)[len(sinr_vals) // 2] if sinr_vals else 0.0
    above_80 = sum(1 for v in rsrp_vals if v > -80) / n * 100

    return {
        "grid": grid_points,
        "coverage_stats": {
            "mean_rsrp": round(mean_rsrp, 2),
            "median_sinr": round(median_sinr, 2),
            "pct_above_minus80dbm": round(above_80, 1),
            "pct_above_minus90dbm": round(sum(1 for v in rsrp_vals if v > -90) / n * 100, 1),
            "pct_above_minus100dbm": round(sum(1 for v in rsrp_vals if v > -100) / n * 100, 1),
            "throughput_estimate_mbps": round(max(0.1, min(1000.0, max(0.1, mean_rsrp + 120) * 1.5)), 1),
        },
        "interference_matrix": {"cells": [str(g["id"]) for g in gnb_layout], "matrix": []},
    }



def _compute_coverage_sync(gnodebs: list, resolution: int, environment: str, cell_type: str) -> dict:
    """Pure sync function — safe to run in thread pool"""
    
    def safe_float(val, default):
        try:
            return float(val) if val is not None else default
        except (TypeError, ValueError):
            return default

    def compute_gnb(gnb_data: dict) -> dict:
        lat = safe_float(gnb_data.get("latitude") or gnb_data.get("lat"), 0.0)
        lon = safe_float(gnb_data.get("longitude") or gnb_data.get("lon") or gnb_data.get("lng"), 0.0)
        power = safe_float(gnb_data.get("power_dbm"), 43.0)
        gain = safe_float(gnb_data.get("antenna_gain_dbi"), 15.0)
        freq = safe_float(gnb_data.get("frequency_mhz"), 3500.0)
        env = str(gnb_data.get("environment") or environment or "urban").lower()
        radius_m = safe_float(gnb_data.get("cell_radius_m"), 500.0)
        gnb_id = str(gnb_data.get("id") or "unknown")

        params = ENV_PARAMS.get(env, ENV_PARAMS["urban"])
        d0 = params["d0"]
        n = params["exponent"]
        f_hz = freq * 1e6
        
        # Precompute constants
        PL_d0 = 20 * math.log10(max(1e-10, 4 * math.pi * d0 * f_hz / 3e8))
        log_d0 = math.log10(max(1.0, d0))
        lat_deg_per_m = 1.0 / 111320.0
        cos_lat = math.cos(math.radians(lat))
        lon_deg_per_m = 1.0 / max(1.0, 111320.0 * cos_lat)

        points = []
        # Use smaller resolution for speed — 20x20 = 400 points max
        res = min(resolution, 20)
        
        for i in range(res):
            for j in range(res):
                dlat_m = (i / res - 0.5) * 2.0 * radius_m
                dlon_m = (j / res - 0.5) * 2.0 * radius_m
                d_m = math.sqrt(dlat_m * dlat_m + dlon_m * dlon_m)

                if d_m > radius_m or d_m < 1.0:
                    continue

                # Path loss
                if d_m <= d0:
                    pl = PL_d0
                else:
                    pl = PL_d0 + 10.0 * n * (math.log10(d_m) - log_d0)

                rsrp = round(power + gain - pl, 1)
                rsrq = round(max(-20.0, rsrp - 15.0), 1)
                sinr = round(max(-10.0, min(40.0, rsrp + 95.0)), 1)
                throughput = round(max(0.1, min(1000.0, max(0.1, sinr * 2.5))), 1)

                points.append({
                    "lat": round(lat + dlat_m * lat_deg_per_m, 6),
                    "lon": round(lon + dlon_m * lon_deg_per_m, 6),
                    "rsrp": rsrp,
                    "rsrq": rsrq,
                    "sinr": sinr,
                    "throughput_mbps": throughput,
                })

        if not points:
            points = [{"lat": lat, "lon": lon, "rsrp": -95.0, "rsrq": -10.0, "sinr": 8.0, "throughput_mbps": 20.0}]

        n_pts = len(points)
        avg_rsrp = sum(p["rsrp"] for p in points) / n_pts
        avg_rsrq = sum(p["rsrq"] for p in points) / n_pts
        avg_sinr = sum(p["sinr"] for p in points) / n_pts
        good = sum(1 for p in points if p["rsrp"] >= -100)

        return {
            "gnodeb_id": gnb_id,
            "center": {"lat": lat, "lon": lon},
            "radius_m": radius_m,
            "points": points,
            "summary": {
                "avg_rsrp": round(avg_rsrp, 2),
                "avg_rsrq": round(avg_rsrq, 2),
                "avg_sinr": round(avg_sinr, 2),
                "coverage_percent": round(good / n_pts * 100, 1),
            }
        }

    cells = {}
    all_points = []
    for gnb in gnodebs:
        result = compute_gnb(gnb)
        cells[result["gnodeb_id"]] = result
        all_points.extend(result["points"])

    good = sum(1 for p in all_points if p["rsrp"] >= -100)
    combined_pct = round(good / max(len(all_points), 1) * 100, 1)

    return {
        "cells": cells,
        "total_gnodebs": len(gnodebs),
        "combined_coverage_percent": combined_pct,
    }


def _run_computation(gnodebs: list, resolution: int, environment: str) -> dict:
    def safe_float(v, d):
        try: return float(v) if v is not None else d
        except: return d

    def compute_one(g: dict) -> dict:
        lat  = safe_float(g.get("latitude") or g.get("lat"), 0.0)
        lon  = safe_float(g.get("longitude") or g.get("lon") or g.get("lng"), 0.0)
        power = safe_float(g.get("power_dbm"), 43.0)
        gain  = safe_float(g.get("antenna_gain_dbi"), 15.0)
        freq  = safe_float(g.get("frequency_mhz"), 3500.0)
        env   = str(g.get("environment") or environment or "urban").lower()
        radius_m = safe_float(g.get("cell_radius_m"), 500.0)
        gnb_id   = str(g.get("id") or "unknown")

        p = ENV_PARAMS.get(env, ENV_PARAMS["urban"])
        d0, n = p["d0"], p["exponent"]
        f_hz  = freq * 1e6
        PL_d0 = 20 * math.log10(max(1e-10, 4 * math.pi * d0 * f_hz / 3e8))
        log_d0 = math.log10(max(1.0, float(d0)))
        lat_m  = 1.0 / 111320.0
        lon_m  = 1.0 / max(1.0, 111320.0 * math.cos(math.radians(lat)))

        res = max(5, min(15, resolution))
        points = []
        for i in range(res):
            for j in range(res):
                dlat = (i/res - 0.5) * 2.0 * radius_m
                dlon = (j/res - 0.5) * 2.0 * radius_m
                d = math.sqrt(dlat*dlat + dlon*dlon)
                if d > radius_m or d < 1.0:
                    continue
                pl = PL_d0 if d <= d0 else PL_d0 + 10.0*n*(math.log10(d)-log_d0)
                rsrp = round(power + gain - pl, 1)
                points.append({
                    "lat": round(lat + dlat*lat_m, 6),
                    "lon": round(lon + dlon*lon_m, 6),
                    "rsrp": rsrp,
                    "rsrq": round(max(-20.0, rsrp - 15.0), 1),
                    "sinr": round(max(-10.0, min(40.0, rsrp + 95.0)), 1),
                    "throughput_mbps": round(max(0.1, min(1000.0, max(0.1, max(-10.0, min(40.0, rsrp + 95.0)) * 2.5))), 1),
                })

        if not points:
            points = [{"lat": lat, "lon": lon, "rsrp": -95.0, "rsrq": -10.0, "sinr": 8.0, "throughput_mbps": 20.0}]

        n_pts = len(points)
        return {
            "gnodeb_id": gnb_id,
            "center": {"lat": lat, "lon": lon},
            "radius_m": radius_m,
            "points": points,
            "summary": {
                "avg_rsrp": round(sum(p["rsrp"] for p in points)/n_pts, 2),
                "avg_rsrq": round(sum(p["rsrq"] for p in points)/n_pts, 2),
                "avg_sinr": round(sum(p["sinr"] for p in points)/n_pts, 2),
                "coverage_percent": round(sum(1 for p in points if p["rsrp"]>=-100)/n_pts*100, 1),
            }
        }

    cells = {}
    all_pts = []
    for g in gnodebs:
        r = compute_one(g)
        cells[r["gnodeb_id"]] = r
        all_pts.extend(r["points"])

    good = sum(1 for p in all_pts if p["rsrp"] >= -100)
    return {
        "cells": cells,
        "total_gnodebs": len(gnodebs),
        "combined_coverage_percent": round(good / max(len(all_pts), 1) * 100, 1),
    }


@router.post("/rf-coverage-legacy")
async def compute_rf_coverage(request: Request, db: AsyncSession = Depends(get_db_session)):
    try:
        raw = await request.body()
        if not raw:
            raise HTTPException(status_code=422, detail="Empty request body")

        try:
            payload = json.loads(raw)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid JSON: {e}")

        if not isinstance(payload, dict):
            raise HTTPException(status_code=422, detail="Body must be a JSON object")

        environment = str(payload.get("environment") or "urban").lower()
        resolution  = int(payload.get("resolution_m") or payload.get("grid_resolution") or 15)

        gnodebs = []

        # PRIMARY: frontend sends gnb_ids — fetch full objects from DB
        if isinstance(payload.get("gnb_ids"), list) and payload["gnb_ids"]:
            import uuid as uuid_lib

            for gnb_id_str in payload["gnb_ids"]:
                try:
                    gnb_uuid = uuid_lib.UUID(str(gnb_id_str))
                except ValueError:
                    logger.warning(f"Invalid UUID: {gnb_id_str}")
                    continue

                result = await db.execute(
                    select(GNodeBPlan).where(GNodeBPlan.id == gnb_uuid)
                )
                gnb = result.scalar_one_or_none()

                if gnb is None:
                    logger.warning(f"gNB {gnb_id_str} not found in DB")
                    continue

                # Try all possible ways coordinates might be stored
                lat = None
                lon = None

                # Case 1: plain float columns named latitude/longitude
                if hasattr(gnb, 'latitude') and gnb.latitude is not None:
                    lat = float(gnb.latitude)
                    lon = float(gnb.longitude)

                # Case 2: PostGIS geometry column — extract with ST_Y/ST_X
                elif hasattr(gnb, 'location') and gnb.location is not None:
                    geo_result = await db.execute(
                        text("SELECT ST_Y(location::geometry), ST_X(location::geometry) FROM gnodeb_plans WHERE id = :id"),
                        {"id": gnb_uuid}
                    )
                    row = geo_result.fetchone()
                    if row:
                        lat, lon = float(row[0]), float(row[1])

                # Case 3: geometry column named 'geom' or 'position'
                elif hasattr(gnb, 'geom') and gnb.geom is not None:
                    geo_result = await db.execute(
                        text("SELECT ST_Y(geom::geometry), ST_X(geom::geometry) FROM gnodeb_plans WHERE id = :id"),
                        {"id": gnb_uuid}
                    )
                    row = geo_result.fetchone()
                    if row:
                        lat, lon = float(row[0]), float(row[1])

                if lat is None or lon is None:
                    logger.error(f"Could not extract coordinates for gNB {gnb_id_str} — skipping")
                    continue

                logger.info(f"gNB {gnb_id_str}: lat={lat}, lon={lon}")

                # Map all possible field names
                def get_field(*names, default=None):
                    for name in names:
                        val = getattr(gnb, name, None)
                        if val is not None:
                            try: return float(val)
                            except: return val
                    return default

                BAND_TO_FREQ = {
                    "n78": 3500, "n77": 3700, "n79": 4700,
                    "n1": 2100, "n3": 1800, "n7": 2600,
                    "n28": 700, "n38": 2600, "n41": 2500,
                    "700": 700, "800": 800, "900": 900,
                    "1800": 1800, "2100": 2100, "2600": 2600,
                    "3500": 3500, "3700": 3700,
                }

                freq_raw = getattr(gnb, 'frequency_mhz', None) or getattr(gnb, 'frequency_band', None) or getattr(gnb, 'frequency', None)
                if freq_raw is not None:
                    freq_str = str(freq_raw).lower().strip()
                    try:
                        frequency_mhz = float(freq_str)
                    except ValueError:
                        frequency_mhz = float(BAND_TO_FREQ.get(freq_str, 3500))
                else:
                    frequency_mhz = 3500.0

                gnodebs.append({
                    "id": str(gnb.id),
                    "latitude":         lat,
                    "longitude":        lon,
                    "height_m":         get_field("height_m", "height", default=25.0),
                    "power_dbm":        get_field("power_dbm", "tx_power_dbm", "tx_power", default=43.0),
                    "antenna_gain_dbi": get_field("antenna_gain_dbi", "antenna_gain", "gain", default=15.0),
                    "frequency_mhz":    frequency_mhz,
                    "azimuth":          get_field("azimuth", "azimuth_deg", default=0.0),
                    "cell_radius_m":    get_field("cell_radius_m", "radius_m", "radius", default=500.0),
                    "environment":      str(getattr(gnb, 'environment', None) or environment),
                    "cell_type":        str(getattr(gnb, 'cell_type', None) or "macro"),
                })

        # FALLBACK: frontend sends full gnodebs list
        elif isinstance(payload.get("gnodebs"), list):
            gnodebs = [g for g in payload["gnodebs"] if isinstance(g, dict)]

        # FALLBACK: single gnodeb object
        elif isinstance(payload.get("gnodeb"), dict):
            gnodebs = [payload["gnodeb"]]

        # FALLBACK: payload is itself a gnodeb
        elif "latitude" in payload or "lat" in payload:
            gnodebs = [payload]

        logger.info(f"Resolved {len(gnodebs)} gNodeBs for RF computation")

        if not gnodebs:
            raise HTTPException(
                status_code=422,
                detail=f"No gNodeB data resolved. gnb_ids={payload.get('gnb_ids')} — verify they are saved to DB before calling rf-coverage"
            )

        loop = asyncio.get_event_loop()
        result = await asyncio.wait_for(
            loop.run_in_executor(_executor, _run_computation, gnodebs, resolution, environment),
            timeout=10.0
        )
        return result

    except HTTPException:
        raise
    except asyncio.TimeoutError:
        raise HTTPException(status_code=500, detail="Computation timed out")
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rf-coverage")
async def compute_rf_coverage(
    payload: RFSimulationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    project_result = await db.execute(
        select(Project.id).where(Project.id == payload.project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    gnodebs = await _load_project_gnbs(
        db,
        payload.project_id,
        payload.gnb_ids,
        payload.environment,
        payload.cell_type,
    )
    if not gnodebs:
        raise HTTPException(
            status_code=422,
            detail=f"No gNodeB data resolved. gnb_ids={payload.gnb_ids} - verify they are saved to DB before calling rf-coverage",
        )

    try:
        return await _simulate_and_store(
            db,
            payload.project_id,
            gnodebs,
            payload.use_hybrid,
            payload.environment,
            payload.cell_type,
            payload.threshold_dbm,
            payload.resolution_m,
        )
    except HTTPException:
        raise
    except asyncio.TimeoutError:
        raise HTTPException(status_code=500, detail="Computation timed out")
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/rf-coverage/status/{task_id}")
async def get_rf_coverage_status(task_id: str, _current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    result = AsyncResult(task_id, app=celery_app)
    payload: dict[str, Any] = {"status": result.status, "result": None}
    if result.successful():
        payload["result"] = result.result
    elif result.failed():
        payload["result"] = {"error": str(result.result)}
    return payload


@router.get("/rf-coverage/latest/{project_id}")
async def get_latest_rf_coverage(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    row = (
        (
            await session.execute(
                select(RFSimulationRun)
                .where(RFSimulationRun.project_id == project_id)
                .order_by(RFSimulationRun.created_at.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="No RF simulation run found")

    return {
        "run_id": str(row.id),
        "heatmap_geojson": row.heatmap_geojson,
        "coverage_holes_geojson": row.coverage_holes_geojson,
        "coverage_stats": row.coverage_stats,
        "interference_matrix": row.interference_matrix,
    }


@router.get("/rf/interference-matrix")
async def get_interference_matrix(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    row = (
        (
            await session.execute(
                select(RFSimulationRun.interference_matrix)
                .where(RFSimulationRun.project_id == project_id)
                .order_by(RFSimulationRun.created_at.desc())
                .limit(1)
            )
        )
        .first()
    )
    if row is None or not row[0]:
        raise HTTPException(status_code=404, detail="Interference matrix not available")

    return {"project_id": str(project_id), "interference_matrix": row[0]}


@router.post("/optimization/placement")
async def optimize_placement(
    payload: PlacementOptimizationRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    try:
        # Validate project exists and user has access
        project_result = await session.execute(
            select(Project).where(Project.id == payload.project_id, Project.user_id == current_user.id)
        )
        project = project_result.scalar_one_or_none()
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

        # Load existing gNBs
        base_layout = await _load_project_gnbs(session, payload.project_id, None, "urban", "macro")

        # Derive bbox: use payload > project geometry > gNB-derived fallback
        if payload.bounding_box:
            bbox = payload.bounding_box
        else:
            try:
                bbox = await _project_bbox(session, payload.project_id)
                # Make sure bbox is not degenerate (point project)
                if abs(bbox["max_lat"] - bbox["min_lat"]) < 1e-4 or abs(bbox["max_lon"] - bbox["min_lon"]) < 1e-4:
                    raise ValueError("bbox too small")
            except Exception as bbox_exc:
                logger.warning(f"[optimize] project bbox unusable ({bbox_exc}), deriving from gNBs")
                if base_layout:
                    bbox = _fallback_bbox_from_gnbs(base_layout, padding_m=2000.0)
                else:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Cannot derive bounding box: place at least one gNB first.",
                    )

        if len(base_layout) >= payload.max_gnb_count:
            return {"status": "ok", "suggestions": []}

        # Hexagonal grid generation
        hex_size_m = 800  # 800m hex size for optimal coverage
        lat_center = (bbox["min_lat"] + bbox["max_lat"]) / 2
        lon_center = (bbox["min_lon"] + bbox["max_lon"]) / 2
        
        # Convert hex size to degrees
        hex_size_lat = hex_size_m / 111320  # meters to degrees latitude
        hex_size_lon = hex_size_m / (111320 * math.cos(math.radians(lat_center)))  # meters to degrees longitude
        
        candidate_points: list[tuple[float, float]] = []
        hex_radius = 4  # Generate hexagons in a 4-hex radius
        
        for q in range(-hex_radius, hex_radius + 1):
            for r in range(-hex_radius, hex_radius + 1):
                # Convert hex axial coordinates to lat/lon
                x = hex_size_lon * (3/2 * q)
                y = hex_size_lat * (math.sqrt(3) * (r + 0.5 * q))
                
                lat = lat_center + y
                lon = lon_center + x
                
                # Check if point is within bbox
                if (bbox["min_lat"] <= lat <= bbox["max_lat"] and 
                    bbox["min_lon"] <= lon <= bbox["max_lon"]):
                    candidate_points.append((lat, lon))

        # ── Local greedy hex-grid optimizer (no AI engine dependency) ──────────
        loop = asyncio.get_event_loop()

        def _local_coverage_pct(layout: list[dict[str, Any]]) -> float:
            """Run local RF fallback in thread pool, return pct_above_minus80dbm."""
            result = _local_rf_fallback(layout, bbox, payload.resolution_m, "urban", "macro")
            return float(result.get("coverage_stats", {}).get("pct_above_minus80dbm", 0.0))

        # Baseline with existing gNBs
        baseline_cov = await asyncio.wait_for(
            loop.run_in_executor(_executor, _local_coverage_pct, list(base_layout)),
            timeout=30.0,
        )
        logger.info(f"[optimize] baseline coverage={baseline_cov:.1f}%  candidates={len(candidate_points)}")

        suggestions: list[dict[str, Any]] = []
        working_layout = [dict(item) for item in base_layout]
        needed = max(payload.max_gnb_count - len(base_layout), 0)

        for idx in range(needed):
            best_gain = 0.0
            best_pos: tuple[float, float] | None = None

            for cand_lat, cand_lon in candidate_points:
                # Skip positions already occupied by a working gNB (within 300 m)
                too_close = any(
                    abs(g["lat"] - cand_lat) < 0.003 and abs(g["lon"] - cand_lon) < 0.003
                    for g in working_layout
                )
                if too_close:
                    continue

                trial_layout = [
                    *working_layout,
                    {
                        "id": f"trial-{idx}-{cand_lat:.5f}-{cand_lon:.5f}",
                        "lat": cand_lat,
                        "lon": cand_lon,
                        "height_m": 25.0,
                        "tx_power_dbm": 46.0,
                        "antenna_gain_dbi": 15.0,
                        "freq_ghz": 3.5,
                    },
                ]
                try:
                    cov = await asyncio.wait_for(
                        loop.run_in_executor(_executor, _local_coverage_pct, trial_layout),
                        timeout=15.0,
                    )
                except asyncio.TimeoutError:
                    continue

                gain = cov - baseline_cov
                if gain > best_gain:
                    best_gain = gain
                    best_pos = (cand_lat, cand_lon)

            if best_pos is None or best_gain <= 0.05:
                logger.info(f"[optimize] no gain at iteration {idx}, stopping.")
                break

            new_lat, new_lon = best_pos
            working_layout.append({
                "id": f"suggested-{idx}",
                "lat": new_lat,
                "lon": new_lon,
                "height_m": 25.0,
                "tx_power_dbm": 46.0,
                "antenna_gain_dbi": 15.0,
                "freq_ghz": 3.5,
            })
            suggestions.append({
                "suggested_lat": new_lat,
                "suggested_lon": new_lon,
                "expected_coverage_gain_pct": round(best_gain, 3),
                "suggested_tx_power_dbm": 46.0,
                "suggested_antenna_gain_dbi": 15.0,
                "suggested_height_m": 25.0,
            })
            baseline_cov += best_gain
            logger.info(f"[optimize] site {idx+1}: lat={new_lat:.5f} lon={new_lon:.5f} +{best_gain:.1f}% → {baseline_cov:.1f}%")
            if baseline_cov >= payload.coverage_target_pct:
                break

        return {"status": "ok", "suggestions": suggestions}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error during optimization: {str(e)}"
        )
