from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DigitalTwinState:
    project_id: str
    scenario_name: str
    current_step: int = 0
    total_steps: int = 0
    kpi_series: list[dict[str, Any]] = field(default_factory=list)
    last_heatmap: dict[str, Any] = field(default_factory=dict)

    def advance(self, step: int, kpi: dict[str, Any], heatmap: dict[str, Any]) -> None:
        self.current_step = step
        self.kpi_series.append(kpi)
        self.last_heatmap = heatmap
