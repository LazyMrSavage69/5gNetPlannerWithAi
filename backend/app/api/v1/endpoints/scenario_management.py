from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.project import Project
from app.models.scenario import Scenario
from app.models.snapshot import Snapshot
from app.models.user import User
from app.schemas.scenario_management import (
    ScenarioCompareRequest,
    ScenarioCompareResponse,
    ScenarioCreate,
    ScenarioRead,
    ScenarioUpdate,
    SnapshotCreate,
    SnapshotRead,
)

router = APIRouter()


def _safe_float(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


async def _get_project_or_404(
    project_id: uuid.UUID,
    current_user: User,
    session: AsyncSession,
) -> Project:
    result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.post("/{project_id}/scenarios", response_model=ScenarioRead, status_code=status.HTTP_201_CREATED)
async def create_scenario(
    project_id: uuid.UUID,
    payload: ScenarioCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Scenario:
    await _get_project_or_404(project_id, current_user, session)
    row = Scenario(
        project_id=project_id,
        name=payload.name,
        description=payload.description,
        config=payload.config,
        rsrp_heatmap=payload.rsrp_heatmap,
        sinr_heatmap=payload.sinr_heatmap,
        kpi_snapshot=payload.kpi_snapshot,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


@router.get("/{project_id}/scenarios", response_model=list[ScenarioRead])
async def list_scenarios(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[Scenario]:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Scenario)
        .where(Scenario.project_id == project_id)
        .order_by(Scenario.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{project_id}/scenarios/{scenario_id}", response_model=ScenarioRead)
async def get_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Scenario:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Scenario).where(Scenario.id == scenario_id, Scenario.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    return row


@router.patch("/{project_id}/scenarios/{scenario_id}", response_model=ScenarioRead)
async def update_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    payload: ScenarioUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Scenario:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Scenario).where(Scenario.id == scenario_id, Scenario.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")

    update = payload.model_dump(exclude_unset=True)
    for key, value in update.items():
        setattr(row, key, value)

    await session.commit()
    await session.refresh(row)
    return row


@router.delete("/{project_id}/scenarios/{scenario_id}")
async def delete_scenario(
    project_id: uuid.UUID,
    scenario_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Scenario).where(Scenario.id == scenario_id, Scenario.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    await session.delete(row)
    await session.commit()
    return {"status": "deleted"}


@router.post("/{project_id}/snapshots", response_model=SnapshotRead, status_code=status.HTTP_201_CREATED)
async def create_snapshot(
    project_id: uuid.UUID,
    payload: SnapshotCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Snapshot:
    await _get_project_or_404(project_id, current_user, session)

    if payload.scenario_id is not None:
        scenario_result = await session.execute(
            select(Scenario).where(Scenario.id == payload.scenario_id, Scenario.project_id == project_id)
        )
        if scenario_result.scalar_one_or_none() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")

    row = Snapshot(
        project_id=project_id,
        scenario_id=payload.scenario_id,
        label=payload.label,
        gnodeb_layout=payload.gnodeb_layout,
        simulation_results=payload.simulation_results,
        kpi_snapshot=payload.kpi_snapshot,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


@router.get("/{project_id}/snapshots", response_model=list[SnapshotRead])
async def list_snapshots(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[Snapshot]:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Snapshot)
        .where(Snapshot.project_id == project_id)
        .order_by(Snapshot.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{project_id}/snapshots/{snapshot_id}", response_model=SnapshotRead)
async def get_snapshot(
    project_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Snapshot:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Snapshot).where(Snapshot.id == snapshot_id, Snapshot.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found")
    return row


@router.delete("/{project_id}/snapshots/{snapshot_id}")
async def delete_snapshot(
    project_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    await _get_project_or_404(project_id, current_user, session)
    result = await session.execute(
        select(Snapshot).where(Snapshot.id == snapshot_id, Snapshot.project_id == project_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found")
    await session.delete(row)
    await session.commit()
    return {"status": "deleted"}


@router.post("/{project_id}/scenarios/compare", response_model=ScenarioCompareResponse)
async def compare_scenarios(
    project_id: uuid.UUID,
    payload: ScenarioCompareRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ScenarioCompareResponse:
    await _get_project_or_404(project_id, current_user, session)

    left_result = await session.execute(
        select(Scenario).where(Scenario.id == payload.left_scenario_id, Scenario.project_id == project_id)
    )
    right_result = await session.execute(
        select(Scenario).where(Scenario.id == payload.right_scenario_id, Scenario.project_id == project_id)
    )
    left = left_result.scalar_one_or_none()
    right = right_result.scalar_one_or_none()

    if left is None or right is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both scenarios not found")

    left_kpi = left.kpi_snapshot or {}
    right_kpi = right.kpi_snapshot or {}
    metric_deltas = {
        "avg_rsrp_delta_dbm": _safe_float(left_kpi.get("avg_rsrp_dbm")) - _safe_float(right_kpi.get("avg_rsrp_dbm")),
        "avg_sinr_delta_db": _safe_float(left_kpi.get("avg_sinr_db")) - _safe_float(right_kpi.get("avg_sinr_db")),
        "coverage_above_minus85_delta_pct": _safe_float(left_kpi.get("rsrp_above_minus85_pct")) - _safe_float(right_kpi.get("rsrp_above_minus85_pct")),
    }

    return ScenarioCompareResponse(
        left=ScenarioRead.model_validate(left),
        right=ScenarioRead.model_validate(right),
        metric_deltas=metric_deltas,
    )
