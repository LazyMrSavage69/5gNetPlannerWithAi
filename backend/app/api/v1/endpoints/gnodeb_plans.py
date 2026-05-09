import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.user import User
from app.schemas.gnodeb_plan import GNodeBPlanCreate, GNodeBPlanRead

router = APIRouter()


def _serialize_plan_row(row: tuple) -> dict:
    return {
        "id": row[0],
        "project_id": row[1],
        "latitude": float(row[2]) if row[2] is not None else None,
        "longitude": float(row[3]) if row[3] is not None else None,
        "height_m": float(row[4]),
        "azimuth": int(row[5]),
        "tilt": int(row[6]),
        "tx_power_dbm": float(row[7]),
        "antenna_gain_dbi": float(row[8]),
        "mechanical_tilt_deg": float(row[9]),
        "electrical_tilt_deg": float(row[10]),
        "frequency_band": row[11],
        "antenna_pattern_type": row[12],
        "antenna_pattern_file": row[13],
        "sector_config": row[14],
        "status": row[15],
        "created_at": row[16],
    }


@router.post("/{project_id}", response_model=GNodeBPlanRead, status_code=status.HTTP_201_CREATED)
@router.post(
    "/{project_id}/gnodeb-plans", response_model=GNodeBPlanRead, status_code=status.HTTP_201_CREATED
)
async def create_gnodeb_plan(
    project_id: uuid.UUID,
    payload: GNodeBPlanCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if payload.location_wkt:
        location_wkt = payload.location_wkt
    else:
        if payload.latitude is None or payload.longitude is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Either location_wkt or latitude/longitude must be provided",
            )
        location_wkt = f"POINT Z({payload.longitude} {payload.latitude} {payload.height_m})"

    plan = GNodeBPlan(
        project_id=project_id,
        location=WKTElement(location_wkt, srid=4326),
        height_m=payload.height_m,
        azimuth=payload.azimuth,
        tilt=payload.tilt,
        tx_power_dbm=payload.tx_power_dbm,
        antenna_gain_dbi=payload.antenna_gain_dbi,
        mechanical_tilt_deg=payload.mechanical_tilt_deg,
        electrical_tilt_deg=payload.electrical_tilt_deg,
        frequency_band=payload.frequency_band,
        antenna_pattern_type=payload.antenna_pattern_type,
        antenna_pattern_file=payload.antenna_pattern_file,
        sector_config=payload.sector_config,
        status=payload.status,
    )
    session.add(plan)
    await session.commit()
    await session.refresh(plan)
    row = (
        await session.execute(
            select(
                GNodeBPlan.id,
                GNodeBPlan.project_id,
                func.ST_Y(GNodeBPlan.location),
                func.ST_X(GNodeBPlan.location),
                GNodeBPlan.height_m,
                GNodeBPlan.azimuth,
                GNodeBPlan.tilt,
                GNodeBPlan.tx_power_dbm,
                GNodeBPlan.antenna_gain_dbi,
                GNodeBPlan.mechanical_tilt_deg,
                GNodeBPlan.electrical_tilt_deg,
                GNodeBPlan.frequency_band,
                GNodeBPlan.antenna_pattern_type,
                GNodeBPlan.antenna_pattern_file,
                GNodeBPlan.sector_config,
                GNodeBPlan.status,
                GNodeBPlan.created_at,
            ).where(GNodeBPlan.id == plan.id)
        )
    ).one()
    return _serialize_plan_row(row)


@router.get("/{project_id}/list", response_model=list[GNodeBPlanRead])
@router.get("/{project_id}/gnodeb-plans", response_model=list[GNodeBPlanRead])
async def list_gnodeb_plans(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    plans_result = await session.execute(
        select(
            GNodeBPlan.id,
            GNodeBPlan.project_id,
            func.ST_Y(GNodeBPlan.location),
            func.ST_X(GNodeBPlan.location),
            GNodeBPlan.height_m,
            GNodeBPlan.azimuth,
            GNodeBPlan.tilt,
            GNodeBPlan.tx_power_dbm,
            GNodeBPlan.antenna_gain_dbi,
            GNodeBPlan.mechanical_tilt_deg,
            GNodeBPlan.electrical_tilt_deg,
            GNodeBPlan.frequency_band,
            GNodeBPlan.antenna_pattern_type,
            GNodeBPlan.antenna_pattern_file,
            GNodeBPlan.sector_config,
            GNodeBPlan.status,
            GNodeBPlan.created_at,
        ).where(GNodeBPlan.project_id == project_id)
    )
    return [_serialize_plan_row(row) for row in plans_result.all()]


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_gnodeb_plan(
    plan_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    try:
        result = await session.execute(
            select(GNodeBPlan, Project)
            .join(Project, GNodeBPlan.project_id == Project.id)
            .where(GNodeBPlan.id == plan_id, Project.user_id == current_user.id)
        )
        row = result.first()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="gNodeB plan not found")

        plan, _project = row
        await session.delete(plan)
        await session.commit()
    except Exception as e:
        await session.rollback()
        # Log the error for debugging
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error deleting gNodeB plan {plan_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"Failed to delete gNodeB plan: {str(e)}"
        )
