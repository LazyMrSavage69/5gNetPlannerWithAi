from __future__ import annotations

import uuid
from typing import Any

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db_session
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.scenario_result import ScenarioResult
from app.models.user import User

router = APIRouter()


def _coverage_cost(kpi: dict[str, Any]) -> float:
    return round(float(kpi.get("antenna_count", 0)) * 25000.0, 2)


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
    return {
        "min_lat": float(row[0]),
        "max_lat": float(row[1]),
        "min_lon": float(row[2]),
        "max_lon": float(row[3]),
    }


def _high_density_layout(layout: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not layout:
        return []
    extra = []
    for idx, item in enumerate(layout):
        if idx % 2 == 0:
            extra.append(
                {
                    **item,
                    "id": f"{item['id']}-hd",
                    "lat": float(item["lat"]) + 0.00025,
                    "lon": float(item["lon"]) - 0.00025,
                    "tx_power_dbm": min(float(item["tx_power_dbm"]) + 1.0, 52.0),
                    "scenario": "UMi",
                }
            )
    return [*layout, *extra]


@router.post("/generate/{project_id}")
async def generate_scenarios(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    gnb_result = await session.execute(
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
    base_layout = [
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
        for row in gnb_result.all()
    ]
    if not base_layout:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No gNodeB plans for project")

    bbox = await _project_bbox(session, project_id)
    async with httpx.AsyncClient(timeout=180.0) as client:
        baseline_response = await client.post(
            f"{settings.ai_engine_url}/rf/compute",
            json={
                "project_id": str(project_id),
                "gnodeb_plans": base_layout,
                "bbox": bbox,
                "resolution_m": 100,
            },
        )
        baseline_response.raise_for_status()
        baseline = baseline_response.json()

        optimized_response = await client.post(
            f"{settings.ai_engine_url}/rf/optimize",
            json={
                "project_id": str(project_id),
                "gnodeb_plans": base_layout,
                "bbox": bbox,
                "resolution_m": 100,
                "iterations": 20,
            },
        )
        optimized_response.raise_for_status()
        optimized = optimized_response.json()

        high_density_layout = _high_density_layout(base_layout)
        dense_response = await client.post(
            f"{settings.ai_engine_url}/rf/compute",
            json={
                "project_id": str(project_id),
                "gnodeb_plans": high_density_layout,
                "bbox": bbox,
                "resolution_m": 100,
            },
        )
        dense_response.raise_for_status()
        dense = dense_response.json()

    rows = [
        ScenarioResult(
            project_id=project_id,
            scenario_name="Scenario A: baseline",
            antenna_layout=base_layout,
            kpi_results={
                **baseline["coverage_stats"],
                "antenna_count": len(base_layout),
                "cost_estimation": _coverage_cost({"antenna_count": len(base_layout)}),
            },
            heatmap_output=baseline["heatmap"],
        ),
        ScenarioResult(
            project_id=project_id,
            scenario_name="Scenario B: AI optimized",
            antenna_layout=optimized["optimized_layout"],
            kpi_results={
                **optimized["kpi_results"],
                "cost_estimation": _coverage_cost(optimized["kpi_results"]),
            },
            heatmap_output=optimized["heatmap"],
        ),
        ScenarioResult(
            project_id=project_id,
            scenario_name="Scenario C: high density urban",
            antenna_layout=high_density_layout,
            kpi_results={
                **dense["coverage_stats"],
                "antenna_count": len(high_density_layout),
                "cost_estimation": _coverage_cost({"antenna_count": len(high_density_layout)}),
            },
            heatmap_output=dense["heatmap"],
        ),
    ]

    await session.execute(delete(ScenarioResult).where(ScenarioResult.project_id == project_id))
    session.add_all(rows)
    await session.commit()

    return {"status": "ok", "scenarios": [row.scenario_name for row in rows]}


@router.get("/{project_id}")
async def list_scenarios(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    rows_result = await session.execute(
        select(ScenarioResult).where(ScenarioResult.project_id == project_id).order_by(ScenarioResult.created_at)
    )
    rows = rows_result.scalars().all()
    return {
        "project_id": str(project_id),
        "scenarios": [
            {
                "id": str(row.id),
                "scenario_name": row.scenario_name,
                "antenna_layout": row.antenna_layout,
                "kpi_results": row.kpi_results,
                "heatmap_output": row.heatmap_output,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
    }


@router.get("/compare/{project_id}")
async def compare_scenarios(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    project_result = await session.execute(
        select(Project.id).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    rows_result = await session.execute(select(ScenarioResult).where(ScenarioResult.project_id == project_id))
    rows = rows_result.scalars().all()
    comparison = []
    for row in rows:
        kpi = row.kpi_results or {}
        comparison.append(
            {
                "scenario": row.scenario_name,
                "coverage_pct": float(kpi.get("rsrp_above_minus85_pct", 0.0)),
                "avg_sinr_db": float(kpi.get("avg_sinr_db", 0.0)),
                "antenna_count": int(kpi.get("antenna_count", len(row.antenna_layout))),
                "cost_estimation": float(kpi.get("cost_estimation", _coverage_cost(kpi))),
            }
        )
    return {"project_id": str(project_id), "comparison": comparison}
