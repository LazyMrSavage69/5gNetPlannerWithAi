from __future__ import annotations

import numpy as np


def generate_coverage_grid(
    bbox: dict,
    resolution_m: float = 50.0,
) -> np.ndarray:
    min_lat = float(bbox["min_lat"])
    max_lat = float(bbox["max_lat"])
    min_lon = float(bbox["min_lon"])
    max_lon = float(bbox["max_lon"])

    center_lat = (min_lat + max_lat) / 2.0
    lat_m = (max_lat - min_lat) * 111_320.0
    lon_m = (max_lon - min_lon) * 111_320.0 * np.cos(np.radians(center_lat))

    n_lat = max(1, int(np.round(lat_m / resolution_m)))
    n_lon = max(1, int(np.round(lon_m / resolution_m)))

    lat_step = (max_lat - min_lat) / n_lat
    lon_step = (max_lon - min_lon) / n_lon

    lat_vals = np.linspace(min_lat, max_lat - lat_step, n_lat) + (lat_step / 2.0)
    lon_vals = np.linspace(min_lon, max_lon - lon_step, n_lon) + (lon_step / 2.0)
    lon_grid, lat_grid = np.meshgrid(lon_vals, lat_vals)

    return np.column_stack((lat_grid.reshape(-1), lon_grid.reshape(-1)))
