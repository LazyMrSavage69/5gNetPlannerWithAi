from __future__ import annotations

import uuid
from typing import Any
import math

import httpx
from geoalchemy2.elements import WKTElement
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.coverage_heatmap import CoverageHeatmap, CoverageMetricType
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.rf_simulation_run import RFSimulationRun
from celery_app import celery_app


def _sync_db_url() -> str:
    return settings.database_url.replace("+asyncpg", "+psycopg2")


def _auto_tune_resolution_m(
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float,
    requested_resolution_m: float,
    max_points: int = 250_000,
) -> float:
    lat_span_m = max(1.0, abs(max_lat - min_lat) * 111_320.0)
    mean_lat = (min_lat + max_lat) / 2.0
    lon_span_m = max(1.0, abs(max_lon - min_lon) * 111_320.0 * max(0.2, abs(math.cos(math.radians(mean_lat)))))
    approx_area_m2 = lat_span_m * lon_span_m
    requested_points = approx_area_m2 / max(requested_resolution_m**2, 1.0)
    if requested_points <= max_points:
        return requested_resolution_m

    tuned_resolution = math.sqrt(approx_area_m2 / max_points)
    return max(requested_resolution_m, tuned_resolution)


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


def _grid_to_geojson(grid: list[dict[str, Any]]) -> dict[str, Any]:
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


@celery_app.task(
    bind=True,
    name="tasks.compute_coverage",
    autoretry_for=(httpx.HTTPError, TimeoutError, ConnectionError),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def compute_coverage_task(
    self: Any,
    project_id: str,
    plan_ids: list[str],
    grid_resolution_m: float = 10.0,
) -> dict[str, Any]:
    sync_engine = create_engine(_sync_db_url(), future=True)
    with Session(sync_engine) as session:
        plan_uuids = [uuid.UUID(item) for item in plan_ids]
        project_uuid = uuid.UUID(project_id)

        bbox_result = session.execute(
            select(
                func.ST_YMin(Project.bbox),
                func.ST_YMax(Project.bbox),
                func.ST_XMin(Project.bbox),
                func.ST_XMax(Project.bbox),
            ).where(Project.id == project_uuid)
        ).first()
        if bbox_result is None:
            raise ValueError("Project not found")

        min_lat, max_lat, min_lon, max_lon = [float(item) for item in bbox_result]
        tuned_resolution_m = _auto_tune_resolution_m(
            min_lat=min_lat,
            max_lat=max_lat,
            min_lon=min_lon,
            max_lon=max_lon,
            requested_resolution_m=float(grid_resolution_m),
        )
        bbox = {"min_lat": min_lat, "max_lat": max_lat, "min_lon": min_lon, "max_lon": max_lon}

        plans_rows = session.execute(
            select(
                GNodeBPlan.id,
                func.ST_Y(GNodeBPlan.location),
                func.ST_X(GNodeBPlan.location),
                GNodeBPlan.height_m,
                GNodeBPlan.tx_power_dbm,
                GNodeBPlan.azimuth,
                GNodeBPlan.tilt,
            ).where(GNodeBPlan.project_id == project_uuid, GNodeBPlan.id.in_(plan_uuids))
        ).all()
        if not plans_rows:
            raise ValueError("No gNodeB plans found")

        gnodeb_payload = [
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
            for row in plans_rows
        ]

        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                f"{settings.ai_engine_url}/rf/compute",
                json={
                    "project_id": project_id,
                    "gnodeb_plans": gnodeb_payload,
                    "bbox": bbox,
                    "grid_resolution_m": tuned_resolution_m,
                },
            )
            response.raise_for_status()
            payload = response.json()

        points = payload["heatmap"]["points"]
        multipoint_wkt = "MULTIPOINT(" + ",".join(
            f"({float(lon)} {float(lat)})" for lat, lon in points
        ) + ")"
        plan_for_storage = uuid.UUID(gnodeb_payload[0]["id"])

        session.execute(delete(CoverageHeatmap).where(CoverageHeatmap.plan_id == plan_for_storage))
        session.add_all(
            [
                CoverageHeatmap(
                    plan_id=plan_for_storage,
                    metric_type=CoverageMetricType.RSRP,
                    grid=WKTElement(multipoint_wkt, srid=4326),
                    values=payload["heatmap"]["rsrp"],
                ),
                CoverageHeatmap(
                    plan_id=plan_for_storage,
                    metric_type=CoverageMetricType.RSRQ,
                    grid=WKTElement(multipoint_wkt, srid=4326),
                    values=payload["heatmap"]["rsrq"],
                ),
                CoverageHeatmap(
                    plan_id=plan_for_storage,
                    metric_type=CoverageMetricType.SINR,
                    grid=WKTElement(multipoint_wkt, srid=4326),
                    values=payload["heatmap"]["sinr"],
                ),
            ]
        )

        project = session.get(Project, project_uuid)
        if project is not None:
            project.status = "heatmap_ready"

        session.commit()
        return payload["coverage_stats"]


@celery_app.task(
    bind=True,
    name="tasks.run_rf_simulation_task",
    autoretry_for=(httpx.HTTPError, TimeoutError, ConnectionError),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def run_rf_simulation_task(
    self: Any,
    project_id: str,
    gnb_ids: list[str],
    use_hybrid: bool,
    threshold_dbm: float,
    resolution_m: float,
) -> dict[str, Any]:
    sync_engine = create_engine(_sync_db_url(), future=True)
    with Session(sync_engine) as session:
        project_uuid = uuid.UUID(project_id)
        gnb_uuids = [uuid.UUID(item) for item in gnb_ids]

        bbox_result = session.execute(
            select(
                func.ST_YMin(Project.bbox),
                func.ST_YMax(Project.bbox),
                func.ST_XMin(Project.bbox),
                func.ST_XMax(Project.bbox),
            ).where(Project.id == project_uuid)
        ).first()
        if bbox_result is None:
            raise ValueError("Project not found")

        bbox = {
            "min_lat": float(bbox_result[0]),
            "max_lat": float(bbox_result[1]),
            "min_lon": float(bbox_result[2]),
            "max_lon": float(bbox_result[3]),
        }

        plans_rows = session.execute(
            select(
                GNodeBPlan.id,
                func.ST_Y(GNodeBPlan.location),
                func.ST_X(GNodeBPlan.location),
                GNodeBPlan.height_m,
                GNodeBPlan.tx_power_dbm,
                GNodeBPlan.antenna_gain_dbi,
                GNodeBPlan.azimuth,
                GNodeBPlan.tilt,
                GNodeBPlan.frequency_band,
            ).where(GNodeBPlan.project_id == project_uuid, GNodeBPlan.id.in_(gnb_uuids))
        ).all()
        if not plans_rows:
            raise ValueError("No gNB plans found")

        gnodeb_payload = [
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
                "scenario": "UMa",
            }
            for row in plans_rows
        ]

        with httpx.Client(timeout=240.0) as client:
            response = client.post(
                f"{settings.ai_engine_url}/rf/simulate",
                json={
                    "project_id": project_id,
                    "gnodeb_plans": gnodeb_payload,
                    "bbox": bbox,
                    "resolution_m": resolution_m,
                    "use_hybrid": use_hybrid,
                },
            )
            response.raise_for_status()
            payload = response.json()

        grid = payload.get("grid", [])
        multipoint_wkt = "MULTIPOINT(" + ",".join(f"({p['lon']} {p['lat']})" for p in grid) + ")"
        lead_plan_id = uuid.UUID(str(gnodeb_payload[0]["id"]))

        session.execute(delete(CoverageHeatmap).where(CoverageHeatmap.plan_id == lead_plan_id))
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

        holes = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [float(p["lon"]), float(p["lat"])],
                    },
                    "properties": {"rsrp_dbm": float(p["rsrp_dbm"]), "threshold_dbm": float(threshold_dbm)},
                }
                for p in grid
                if float(p["rsrp_dbm"]) < float(threshold_dbm)
            ],
        }

        session.add(
            RFSimulationRun(
                project_id=project_uuid,
                threshold_dbm=float(threshold_dbm),
                use_hybrid=bool(use_hybrid),
                heatmap_geojson=_grid_to_geojson(grid),
                coverage_stats=payload.get("coverage_stats", {}),
                interference_matrix=payload.get("interference_matrix", {}),
                coverage_holes_geojson=holes,
            )
        )
        session.commit()

        return {
            "status": "ok",
            "coverage_stats": payload.get("coverage_stats", {}),
            "interference_matrix": payload.get("interference_matrix", {}),
            "heatmap_geojson": _grid_to_geojson(grid),
            "coverage_holes_geojson": holes,
        }
