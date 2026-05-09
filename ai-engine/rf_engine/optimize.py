from __future__ import annotations

from typing import Any

import numpy as np

from rf_engine.aggregator import aggregate_heatmap
from rf_engine.grid import generate_coverage_grid


def _objective(heatmap: dict[str, Any], antenna_count: int, rsrp_threshold: float = -95.0) -> tuple[float, dict]:
    rsrp = np.asarray(heatmap["rsrp"], dtype=float)
    sinr = np.asarray(heatmap["sinr"], dtype=float)
    coverage = float(np.mean(rsrp > rsrp_threshold))
    interference_penalty = float(np.mean(np.clip(5.0 - sinr, 0.0, None)))
    count_penalty = float(antenna_count) / 20.0
    score = (coverage * 0.6) - (interference_penalty * 0.25) - (count_penalty * 0.15)
    return score, {
        "coverage_pct": coverage * 100.0,
        "avg_sinr_db": float(np.mean(sinr)),
        "interference_penalty": interference_penalty,
    }


def _minimum_height_above_local_rooftop(gnb: dict[str, Any], clearance_m: float = 3.0) -> float:
    direct = gnb.get("nearest_building_max_height_m")
    if direct is not None:
        try:
            return float(direct) + clearance_m
        except (TypeError, ValueError):
            pass

    samples = gnb.get("nearby_buildings")
    if isinstance(samples, list):
        heights = []
        for sample in samples:
            if not isinstance(sample, dict):
                continue
            distance = sample.get("distance_m")
            height = sample.get("height_m")
            try:
                if distance is not None and height is not None and float(distance) <= 20.0:
                    heights.append(float(height))
            except (TypeError, ValueError):
                continue
        if heights:
            return max(heights) + clearance_m

    return 0.0


def _candidate_layout(base_layout: list[dict[str, Any]], rng: np.random.Generator) -> list[dict[str, Any]]:
    candidates = []
    for gnb in base_layout:
        jitter_lat = rng.normal(0.0, 0.00035)
        jitter_lon = rng.normal(0.0, 0.00035)
        candidates.append(
            {
                **gnb,
                "lat": float(gnb["lat"]) + float(jitter_lat),
                "lon": float(gnb["lon"]) + float(jitter_lon),
                "height_m": max(
                    float(gnb.get("height_m", 25.0)),
                    _minimum_height_above_local_rooftop(gnb),
                ),
                "tx_power_dbm": float(np.clip(float(gnb.get("tx_power_dbm", 46.0)) + rng.normal(0, 1.5), 35.0, 52.0)),
                "azimuth": float((float(gnb.get("azimuth", 0.0)) + rng.normal(0, 18.0)) % 360.0),
                "scenario": gnb.get("scenario", "UMa"),
            }
        )
    if len(candidates) > 3 and rng.random() < 0.35:
        drop_idx = int(rng.integers(0, len(candidates)))
        candidates.pop(drop_idx)
    return candidates


def bayesian_optimize_layout(
    project_id: str,
    base_layout: list[dict[str, Any]],
    bbox: dict[str, float],
    resolution_m: float = 100.0,
    iterations: int = 16,
    seed: int = 20260414,
    use_hybrid: bool = False,
) -> dict[str, Any]:
    if not base_layout:
        return {"project_id": project_id, "optimized_layout": [], "kpi_results": {}, "heatmap": {}}

    rng = np.random.default_rng(seed)
    grid = generate_coverage_grid(bbox, resolution_m)

    incumbent_layout = [dict(item) for item in base_layout]
    incumbent_heatmap = aggregate_heatmap(grid, incumbent_layout, use_hybrid=use_hybrid)
    incumbent_score, incumbent_kpi = _objective(incumbent_heatmap, len(incumbent_layout))

    for _ in range(iterations):
        candidate_layout = _candidate_layout(incumbent_layout, rng)
        candidate_heatmap = aggregate_heatmap(grid, candidate_layout, use_hybrid=use_hybrid)
        candidate_score, candidate_kpi = _objective(candidate_heatmap, len(candidate_layout))
        if candidate_score > incumbent_score:
            incumbent_score = candidate_score
            incumbent_layout = candidate_layout
            incumbent_heatmap = candidate_heatmap
            incumbent_kpi = candidate_kpi

    return {
        "project_id": project_id,
        "optimized_layout": incumbent_layout,
        "kpi_results": {
            **incumbent_kpi,
            "antenna_count": len(incumbent_layout),
            "cost_estimation": round(len(incumbent_layout) * 25000.0, 2),
        },
        "heatmap": incumbent_heatmap,
    }
