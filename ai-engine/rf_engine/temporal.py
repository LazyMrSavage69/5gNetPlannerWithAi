from __future__ import annotations

from typing import Any

import numpy as np

from rf_engine.aggregator import aggregate_heatmap
from rf_engine.environment import parameters_for
from rf_engine.grid import generate_coverage_grid
from rf_engine.mobility import initialize_ues, step_grid_mobility, step_random_waypoint


def _traffic_multiplier(tick: int, steps: int) -> float:
    base = 0.8 + 0.4 * np.sin((2.0 * np.pi * tick) / max(steps, 2))
    return float(np.clip(base, 0.45, 1.35))


def _load_from_ues(best_server: list[str], gnodeb_list: list[dict[str, Any]]) -> dict[str, float]:
    if not gnodeb_list:
        return {}
    gnb_ids = [str(item["id"]) for item in gnodeb_list]
    counts = {gid: 0 for gid in gnb_ids}
    for sid in best_server:
        if sid in counts:
            counts[sid] += 1
    total = max(sum(counts.values()), 1)
    return {gid: counts[gid] / total for gid in gnb_ids}


def run_temporal_simulation(
    project_id: str,
    scenario_name: str,
    gnodeb_list: list[dict[str, Any]],
    bbox: dict[str, float],
    steps: int = 12,
    resolution_m: float = 120.0,
    ue_count: int = 200,
    mobility_model: str = "random_waypoint",
    calibration: dict[str, float] | None = None,
    environment: str = "urban",
    cell_type: str = "macro",
    seed: int = 20260414,
) -> dict[str, Any]:
    calibration = calibration or {}
    speed_factor = float(calibration.get("mobility_speed_factor", 1.0))
    rng = np.random.default_rng(seed)
    coverage_grid = generate_coverage_grid(bbox, resolution_m)
    ue_positions = initialize_ues(bbox, ue_count=ue_count, seed=seed + 11)

    heatmap_series: list[dict[str, Any]] = []
    kpi_series: list[dict[str, Any]] = []
    ue_tracks: list[dict[str, Any]] = []
    prev_best = None

    env_params = parameters_for(environment, cell_type)
    enriched_gnodeb = [
        {
            **item,
            "scenario": item.get("scenario", env_params.scenario),
            "environment": item.get("environment", environment),
            "cell_type": item.get("cell_type", cell_type),
            "path_loss_exponent": float(item.get("path_loss_exponent", env_params.path_loss_exponent)),
            "shadow_std_db": float(item.get("shadow_std_db", env_params.shadow_std_db)),
            "reference_distance_m": float(item.get("reference_distance_m", env_params.reference_distance_m)),
        }
        for item in gnodeb_list
    ]

    for tick in range(steps):
        traffic_factor = _traffic_multiplier(tick, steps)
        heatmap = aggregate_heatmap(coverage_grid, enriched_gnodeb, calibration=calibration)
        ue_eval = aggregate_heatmap(ue_positions, enriched_gnodeb, calibration=calibration)

        ue_best = ue_eval["best_server"]
        handovers = 0
        if prev_best is not None:
            prev_arr = np.asarray(prev_best, dtype=object)
            curr_arr = np.asarray(ue_best, dtype=object)
            handovers = int(np.sum(prev_arr != curr_arr))
        prev_best = ue_best

        rsrp = np.asarray(heatmap["rsrp"], dtype=float)
        sinr = np.asarray(heatmap["sinr"], dtype=float)
        load_by_cell = _load_from_ues(ue_best, gnodeb_list)
        avg_load = float(np.mean(list(load_by_cell.values()))) if load_by_cell else 0.0
        throughput = float(np.clip(35.0 + (np.mean(sinr) * 1.8) - (avg_load * 20.0), 3.0, 180.0))
        throughput *= traffic_factor
        latency = float(np.clip(14.0 + avg_load * 40.0 + max(0.0, 8.0 - np.mean(sinr)), 6.0, 120.0))

        heatmap_series.append(
            {
                "t": tick,
                "metric_default": "RSRP",
                "points": heatmap["points"],
                "rsrp": heatmap["rsrp"],
                "rsrq": heatmap["rsrq"],
                "sinr": heatmap["sinr"],
            }
        )
        kpi_series.append(
            {
                "t": tick,
                "throughput_mbps": throughput,
                "latency_ms": latency,
                "avg_cell_load": avg_load,
                "coverage_pct": float(np.mean(rsrp > -85.0) * 100.0),
                "avg_sinr_db": float(np.mean(sinr)),
                "handovers": handovers,
                "traffic_factor": traffic_factor,
            }
        )
        ue_tracks.append(
            {
                "t": tick,
                "positions": ue_positions.tolist(),
                "best_server": ue_best,
            }
        )

        if mobility_model == "grid":
            ue_positions = step_grid_mobility(ue_positions, bbox, tick)
        else:
            ue_positions = step_random_waypoint(
                ue_positions, bbox, speed_mps=1.6 * speed_factor, dt_s=30.0, rng=rng
            )

    summary = {
        "avg_throughput_mbps": float(np.mean([item["throughput_mbps"] for item in kpi_series])),
        "avg_latency_ms": float(np.mean([item["latency_ms"] for item in kpi_series])),
        "avg_coverage_pct": float(np.mean([item["coverage_pct"] for item in kpi_series])),
        "avg_handovers": float(np.mean([item["handovers"] for item in kpi_series])),
    }
    return {
        "status": "ok",
        "project_id": project_id,
        "scenario_name": scenario_name,
        "steps": steps,
        "ue_count": ue_count,
        "heatmap_series": heatmap_series,
        "ue_tracks": ue_tracks,
        "kpi_series": kpi_series,
        "summary": summary,
    }
