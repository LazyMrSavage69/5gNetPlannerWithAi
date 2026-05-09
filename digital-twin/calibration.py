from __future__ import annotations

from typing import Any
from math import sqrt


def _clip(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _sign(value: float) -> float:
    if value > 0:
        return 1.0
    if value < 0:
        return -1.0
    return 0.0


def compute_error_metrics(sim_summary: dict[str, float], real_kpi: dict[str, Any]) -> dict[str, float]:
    sim_throughput = float(sim_summary.get("avg_throughput_mbps", 0.0))
    sim_latency = float(sim_summary.get("avg_latency_ms", 0.0))
    real_throughput = float(real_kpi.get("throughput_mbps", 0.0))
    real_latency = float(real_kpi.get("latency_ms", 0.0))
    real_session = float(real_kpi.get("session_success_rate", 0.0))

    err_tp = real_throughput - sim_throughput
    err_lat = real_latency - sim_latency
    err_success = real_session - float(sim_summary.get("avg_coverage_pct", 0.0))
    rmse = float(sqrt((err_tp**2 + err_lat**2 + err_success**2) / 3.0))
    return {
        "throughput_error": err_tp,
        "latency_error": err_lat,
        "session_success_error": err_success,
        "rmse": rmse,
    }


def adjust_rf_parameters(
    previous_params: dict[str, float] | None,
    errors: dict[str, float],
) -> dict[str, float]:
    prev = previous_params or {}
    pathloss_offset = float(prev.get("pathloss_offset_db", 0.0))
    interference_scale = float(prev.get("interference_scale", 1.0))
    mobility_speed_factor = float(prev.get("mobility_speed_factor", 1.0))

    pathloss_offset -= 0.02 * errors["throughput_error"]
    pathloss_offset += 0.03 * errors["latency_error"]
    interference_scale += 0.01 * _sign(errors["session_success_error"])
    mobility_speed_factor += 0.01 * _sign(errors["latency_error"])

    return {
        "pathloss_offset_db": float(_clip(pathloss_offset, -12.0, 12.0)),
        "interference_scale": float(_clip(interference_scale, 0.6, 1.8)),
        "mobility_speed_factor": float(_clip(mobility_speed_factor, 0.5, 1.7)),
    }
