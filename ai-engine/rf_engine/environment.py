from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

EnvironmentName = Literal["urban", "dense_urban", "suburban", "rural"]
CellTypeName = Literal["macro", "micro"]


@dataclass(frozen=True)
class EnvironmentParameters:
    scenario: str
    path_loss_exponent: float
    shadow_std_db: float
    reference_distance_m: float


# BUG 6 — exact ENV_PARAMS from specification
DEFAULT_ENVIRONMENT_PROFILES: dict[EnvironmentName, EnvironmentParameters] = {
    "rural": EnvironmentParameters(
        scenario="Rural",
        path_loss_exponent=3.5,
        shadow_std_db=6.0,
        reference_distance_m=100.0,
    ),
    "suburban": EnvironmentParameters(
        scenario="Suburban",
        path_loss_exponent=3.8,
        shadow_std_db=7.0,
        reference_distance_m=100.0,
    ),
    "urban": EnvironmentParameters(
        scenario="UMa",
        path_loss_exponent=4.0,
        shadow_std_db=8.0,
        reference_distance_m=100.0,
    ),
    "dense_urban": EnvironmentParameters(
        scenario="UMi",
        path_loss_exponent=4.2,
        shadow_std_db=10.0,
        reference_distance_m=50.0,
    ),
}

# BUG 6 — cell type antenna height
CELL_HEIGHT: dict[str, float] = {"macro": 25.0, "micro": 10.0}


def parameters_for(environment: str, cell_type: str) -> EnvironmentParameters:
    env = (environment or "urban").strip().lower()
    cell = (cell_type or "macro").strip().lower()
    # Dense urban and urban+micro default to UMi-like profile.
    if env == "urban" and cell == "micro":
        env = "dense_urban"
    if env not in DEFAULT_ENVIRONMENT_PROFILES:
        env = "urban"
    return DEFAULT_ENVIRONMENT_PROFILES[env]  # type: ignore[index]


def cell_height_for(cell_type: str) -> float:
    """Return default antenna height (m) for a given cell type."""
    return CELL_HEIGHT.get((cell_type or "macro").strip().lower(), 25.0)

