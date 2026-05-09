from __future__ import annotations

import numpy as np


def initialize_ues(
    bbox: dict[str, float],
    ue_count: int,
    seed: int = 20260414,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    lat = rng.uniform(bbox["min_lat"], bbox["max_lat"], size=ue_count)
    lon = rng.uniform(bbox["min_lon"], bbox["max_lon"], size=ue_count)
    return np.column_stack((lat, lon))


def step_random_waypoint(
    ue_positions: np.ndarray,
    bbox: dict[str, float],
    speed_mps: float,
    dt_s: float,
    rng: np.random.Generator,
) -> np.ndarray:
    step_m = max(speed_mps * dt_s, 0.5)
    center_lat = float(np.mean(ue_positions[:, 0]))
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lon = 111_320.0 * np.cos(np.radians(center_lat))

    theta = rng.uniform(0.0, 2.0 * np.pi, size=ue_positions.shape[0])
    dlat = (step_m * np.sin(theta)) / meters_per_deg_lat
    dlon = (step_m * np.cos(theta)) / np.maximum(meters_per_deg_lon, 1e-6)
    moved = ue_positions + np.column_stack((dlat, dlon))

    moved[:, 0] = np.clip(moved[:, 0], bbox["min_lat"], bbox["max_lat"])
    moved[:, 1] = np.clip(moved[:, 1], bbox["min_lon"], bbox["max_lon"])
    return moved


def step_grid_mobility(
    ue_positions: np.ndarray,
    bbox: dict[str, float],
    tick: int,
) -> np.ndarray:
    shift_lat = ((tick % 4) - 1.5) * 0.00005
    shift_lon = (((tick + 2) % 4) - 1.5) * 0.00005
    moved = ue_positions + np.array([shift_lat, shift_lon], dtype=float)
    moved[:, 0] = np.clip(moved[:, 0], bbox["min_lat"], bbox["max_lat"])
    moved[:, 1] = np.clip(moved[:, 1], bbox["min_lon"], bbox["max_lon"])
    return moved
