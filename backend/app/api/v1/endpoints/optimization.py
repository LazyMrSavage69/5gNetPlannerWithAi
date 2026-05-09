from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.user import User
from app.api.v1.endpoints import simulation as simulation_endpoints

router = APIRouter()


@router.post("/placement")
async def optimize_placement(
    payload: simulation_endpoints.PlacementOptimizationRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    return await simulation_endpoints.optimize_placement(
        payload=payload,
        current_user=current_user,
        session=session,
    )
