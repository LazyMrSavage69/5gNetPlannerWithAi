from __future__ import annotations

import traceback
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User

router = APIRouter()


class EnvironmentConfigRequest(BaseModel):
    environment: Literal["urban", "dense_urban", "suburban", "rural"] = "urban"
    cell_type: Literal["macro", "micro"] = "macro"
    scenario_id: str = Field(default="default", min_length=1)


class EnvironmentConfigResponse(BaseModel):
    status: str
    environment: str
    cell_type: str
    scenario_id: str
    parameters: dict[str, float | str]
    updated_at: str


# Local fallback parameters so the endpoint works even if AI engine is down
_ENV_PARAMS: dict[str, dict[str, float | str]] = {
    "rural":       {"path_loss_exponent": 3.5, "shadow_std_db": 6.0,  "reference_distance_m": 100.0, "scenario": "Rural"},
    "suburban":    {"path_loss_exponent": 3.8, "shadow_std_db": 7.0,  "reference_distance_m": 100.0, "scenario": "Suburban"},
    "urban":       {"path_loss_exponent": 4.0, "shadow_std_db": 8.0,  "reference_distance_m": 100.0, "scenario": "UMa"},
    "dense_urban": {"path_loss_exponent": 4.2, "shadow_std_db": 10.0, "reference_distance_m": 50.0,  "scenario": "UMi"},
}


def _resolve_env(environment: str, cell_type: str) -> str:
    env = environment.strip().lower()
    if env == "urban" and cell_type == "micro":
        env = "dense_urban"
    return env if env in _ENV_PARAMS else "urban"


@router.post("/environment", response_model=EnvironmentConfigResponse)
async def set_simulation_environment(
    payload: EnvironmentConfigRequest,
    _current_user: User = Depends(get_current_user),
) -> EnvironmentConfigResponse:
    resolved = _resolve_env(payload.environment, payload.cell_type)
    params = dict(_ENV_PARAMS[resolved])

    # Try to forward to AI engine; if it's down, use local params
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{settings.ai_engine_url}/rf/environment",
                json=payload.model_dump(),
            )
            response.raise_for_status()
            data = response.json()
            params = dict(data.get("parameters", params))
    except Exception:
        # AI engine unreachable — not fatal, use local params
        traceback.print_exc()

    return EnvironmentConfigResponse(
        status="ok",
        environment=payload.environment,
        cell_type=payload.cell_type,
        scenario_id=payload.scenario_id,
        parameters=params,
        updated_at=datetime.now(tz=timezone.utc).isoformat(),
    )
