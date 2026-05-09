from __future__ import annotations

import uuid
from typing import Any
import json

from celery.result import AsyncResult
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.coverage_heatmap import CoverageHeatmap, CoverageMetricType
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.user import User
from app.tasks.rf_tasks import compute_coverage_task
from celery_app import celery_app

router = APIRouter()


class CoverageComputeRequest(BaseModel):
    plan_ids: list[str] | None = None
    grid_resolution_m: float = Field(default=10.0, ge=5.0, le=50.0)


@router.post("/compute/{project_id}")
async def trigger_coverage_compute(
    project_id: uuid.UUID,
    body: CoverageComputeRequest | list[str] | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if isinstance(body, list):
        plan_ids = body
        grid_resolution_m = 10.0
    else:
        plan_ids = body.plan_ids if body is not None else None
        grid_resolution_m = body.grid_resolution_m if body is not None else 10.0

    if not plan_ids:
        plans_result = await session.execute(select(GNodeBPlan.id).where(GNodeBPlan.project_id == project_id))
        plan_ids = [str(row[0]) for row in plans_result.all()]
    if not plan_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No gNodeB plans available")

    try:
        task = compute_coverage_task.delay(str(project_id), plan_ids, grid_resolution_m)
    except TypeError:
        task = compute_coverage_task.delay(str(project_id), plan_ids)
    return {"task_id": task.id, "status": "queued"}


@router.get("/status/{task_id}")
async def get_coverage_status(task_id: str, _current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    task_result = AsyncResult(task_id, app=celery_app)
    payload = {"status": task_result.status, "result": None}
    if task_result.successful():
        payload["result"] = task_result.result
    elif task_result.failed():
        payload["result"] = {"error": str(task_result.result)}
    return payload


@router.get("/heatmap/{project_id}")
async def get_heatmap(
    project_id: uuid.UUID,
    metric: CoverageMetricType = Query(...),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10000, ge=1, le=50000),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    heatmap_result = await session.execute(
        select(
            func.ST_AsGeoJSON(CoverageHeatmap.grid),
            CoverageHeatmap.values,
        )
        .join(GNodeBPlan, CoverageHeatmap.plan_id == GNodeBPlan.id)
        .where(GNodeBPlan.project_id == project_id, CoverageHeatmap.metric_type == metric)
        .order_by(CoverageHeatmap.created_at.desc())
        .limit(1)
    )
    row = heatmap_result.first()
    if row is None:
        return {
            "metric": metric.value, "points": [], "values": [],
            "stats": {"count": 0, "min": None, "max": None, "avg": None},
            "page": page, "page_size": page_size, "total_points": 0,
        }

    geojson_text, values = row
    geojson = json.loads(geojson_text) if isinstance(geojson_text, str) else geojson_text
    points_lon_lat = geojson.get("coordinates", []) if isinstance(geojson, dict) else []
    points_lat_lon = [[float(lat), float(lon)] for lon, lat in points_lon_lat]
    total = len(points_lat_lon)

    start = (page - 1) * page_size
    end = min(start + page_size, total)
    sliced_points = points_lat_lon[start:end]
    sliced_values = values[start:end]

    values_float = [float(item) for item in values]
    stats = {
        "count": total,
        "min": min(values_float) if values_float else None,
        "max": max(values_float) if values_float else None,
        "avg": (sum(values_float) / len(values_float)) if values_float else None,
    }

    return {
        "metric": metric.value,
        "points": sliced_points,
        "values": sliced_values,
        "stats": stats,
        "page": page,
        "page_size": page_size,
        "total_points": total,
    }
