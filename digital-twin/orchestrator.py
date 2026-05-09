from __future__ import annotations

from typing import Any
from pathlib import Path
import sys

try:
    from .calibration import adjust_rf_parameters, compute_error_metrics
    from .free5gc_interface import send_scenario_to_free5gc
    from .state import DigitalTwinState
except ImportError:
    current_dir = Path(__file__).resolve().parent
    if str(current_dir) not in sys.path:
        sys.path.insert(0, str(current_dir))
    from calibration import adjust_rf_parameters, compute_error_metrics
    from free5gc_interface import send_scenario_to_free5gc
    from state import DigitalTwinState


def simulate_digital_twin(
    project_id: str,
    scenario_name: str,
    simulation_payload: dict[str, Any],
    free5gc_mode: str = "auto",
    free5gc_kpi_url: str = "http://free5gc:8000/metrics",
    ueransim_config_url: str = "http://ueransim:8081/config",
    ueransim_control_url: str = "http://ueransim:8081/control",
    free5gc_timeout_seconds: float = 12.0,
    previous_calibration: dict[str, float] | None = None,
) -> dict[str, Any]:
    state = DigitalTwinState(
        project_id=project_id,
        scenario_name=scenario_name,
        total_steps=int(simulation_payload.get("steps", 0)),
    )

    heatmap_series = simulation_payload.get("heatmap_series", [])
    kpi_series = simulation_payload.get("kpi_series", [])
    for tick, (kpi, heatmap) in enumerate(zip(kpi_series, heatmap_series)):
        state.advance(step=tick, kpi=kpi, heatmap=heatmap)

    real_kpi = send_scenario_to_free5gc(
        project_id=project_id,
        scenario={
            "scenario_name": scenario_name,
            "antenna_layout": simulation_payload.get("antenna_layout", []),
            "ue_traffic_profiles": simulation_payload.get("ue_traffic_profiles", []),
            "network_slicing": simulation_payload.get("network_slicing", {}),
            "mobility_patterns": {
                "kpi_points": len(kpi_series),
                "ue_count": int(simulation_payload.get("ue_count", 0)),
            },
        },
        mode=free5gc_mode,
        free5gc_kpi_url=free5gc_kpi_url,
        ueransim_config_url=ueransim_config_url,
        ueransim_control_url=ueransim_control_url,
        timeout_seconds=free5gc_timeout_seconds,
    )
    errors = compute_error_metrics(simulation_payload.get("summary", {}), real_kpi)
    adjusted_params = adjust_rf_parameters(previous_calibration, errors)

    return {
        "project_id": project_id,
        "scenario_name": scenario_name,
        "state": {
            "current_step": state.current_step,
            "total_steps": state.total_steps,
            "kpi_points": len(state.kpi_series),
        },
        "network_validation_kpi": real_kpi,
        "calibration_report": {
            "errors": errors,
            "adjusted_parameters": adjusted_params,
        },
    }
