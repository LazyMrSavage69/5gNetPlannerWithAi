from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_module(module_name: str, relative_path: str):
    project_root = Path(__file__).resolve().parents[2]
    module_path = project_root / relative_path
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module: {module_name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_calibration_adjustment_bounds() -> None:
    calibration_module = _load_module("digital_twin_calibration", "digital-twin/calibration.py")
    adjusted = calibration_module.adjust_rf_parameters(
        previous_params={"pathloss_offset_db": 11.8, "interference_scale": 1.79, "mobility_speed_factor": 1.69},
        errors={"throughput_error": -200.0, "latency_error": 200.0, "session_success_error": 200.0, "rmse": 0.0},
    )
    assert -12.0 <= adjusted["pathloss_offset_db"] <= 12.0
    assert 0.6 <= adjusted["interference_scale"] <= 1.8
    assert 0.5 <= adjusted["mobility_speed_factor"] <= 1.7


def test_free5gc_auto_fallback_to_mock() -> None:
    free5gc_module = _load_module("digital_twin_free5gc", "digital-twin/free5gc_interface.py")
    result = free5gc_module.send_scenario_to_free5gc(
        project_id="p1",
        scenario={"scenario_name": "Scenario A: baseline", "antenna_layout": [{"id": "a"}, {"id": "b"}]},
        mode="auto",
        free5gc_kpi_url="http://127.0.0.1:1/metrics",
        ueransim_config_url="http://127.0.0.1:1/config",
        ueransim_control_url="http://127.0.0.1:1/control",
        timeout_seconds=0.2,
    )
    assert result["mode"] == "mock"
    assert "throughput_mbps" in result
    assert "latency_ms" in result
