from __future__ import annotations

from typing import Any

import numpy as np

from rf_engine.models.pathloss import compute_pathloss, los_probability
from rf_engine.hybrid import hybrid_corrector

EARTH_RADIUS_M = 6_371_000.0


def compute_rsrp(
    tx_power_dbm: float | np.ndarray,
    pathloss_db: float | np.ndarray,
    antenna_gain_dbi: float = 15.0,
    cable_loss_db: float = 2.0,
) -> np.ndarray:
    tx = np.asarray(tx_power_dbm, dtype=float)
    pl = np.asarray(pathloss_db, dtype=float)
    return tx + antenna_gain_dbi - cable_loss_db - pl


def compute_sinr(
    rsrp_serving: float | np.ndarray,
    rsrp_interferers: list[float] | np.ndarray,
    noise_power_dbm: float = -100.0,
) -> np.ndarray:
    serving_mw = 10.0 ** (np.asarray(rsrp_serving, dtype=float) / 10.0)
    interferer_arr = np.asarray(rsrp_interferers, dtype=float)
    if interferer_arr.ndim == 1:
        interf_mw = np.sum(10.0 ** (interferer_arr / 10.0))
    else:
        interf_mw = np.sum(10.0 ** (interferer_arr / 10.0), axis=1)
    noise_mw = 10.0 ** (noise_power_dbm / 10.0)
    sinr_linear = serving_mw / (interf_mw + noise_mw + 1e-12)
    return 10.0 * np.log10(sinr_linear)


def compute_rsrq(rsrp_dbm: float | np.ndarray, rssi_dbm: float | np.ndarray) -> np.ndarray:
    n_rb = 100.0
    rsrp_mw = 10.0 ** (np.asarray(rsrp_dbm, dtype=float) / 10.0)
    rssi_mw = 10.0 ** (np.asarray(rssi_dbm, dtype=float) / 10.0)
    rsrq_linear = n_rb * rsrp_mw / np.maximum(rssi_mw, 1e-12)
    return 10.0 * np.log10(np.maximum(rsrq_linear, 1e-12))


def _haversine_2d(points_latlon: np.ndarray, gnb_latlon: np.ndarray) -> np.ndarray:
    lat1 = np.radians(points_latlon[:, 0:1])
    lon1 = np.radians(points_latlon[:, 1:2])
    lat2 = np.radians(gnb_latlon[:, 0])[None, :]
    lon2 = np.radians(gnb_latlon[:, 1])[None, :]

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2.0) ** 2
    c = 2.0 * np.arctan2(np.sqrt(a), np.sqrt(1.0 - a))
    return EARTH_RADIUS_M * c


def _neighbor_cells(gnb_ids: np.ndarray, gnb_latlon: np.ndarray) -> dict[str, list[str]]:
    if len(gnb_ids) <= 1:
        return {str(gnb_id): [] for gnb_id in gnb_ids}

    pairwise = _haversine_2d(gnb_latlon, gnb_latlon)
    neighbors: dict[str, list[str]] = {}
    for i, gnb_id in enumerate(gnb_ids):
        distances = pairwise[i]
        candidate_idx = np.where((distances > 0.0) & (distances <= 1500.0))[0]
        if candidate_idx.size == 0:
            neighbors[str(gnb_id)] = []
            continue
        sorted_idx = candidate_idx[np.argsort(distances[candidate_idx])][:6]
        neighbors[str(gnb_id)] = [str(gnb_ids[idx]) for idx in sorted_idx]
    return neighbors


def _bearing_deg(points_latlon: np.ndarray, gnb_latlon: np.ndarray) -> np.ndarray:
    lat1 = np.radians(gnb_latlon[:, 0])[None, :]
    lon1 = np.radians(gnb_latlon[:, 1])[None, :]
    lat2 = np.radians(points_latlon[:, 0:1])
    lon2 = np.radians(points_latlon[:, 1:2])

    dlon = lon2 - lon1
    x = np.sin(dlon) * np.cos(lat2)
    y = np.cos(lat1) * np.sin(lat2) - np.sin(lat1) * np.cos(lat2) * np.cos(dlon)
    bearing = (np.degrees(np.arctan2(x, y)) + 360.0) % 360.0
    return bearing


def _sector_gain_db(bearing_deg: np.ndarray, azimuth_deg: np.ndarray) -> np.ndarray:
    sector_offsets = np.array([0.0, 120.0, 240.0], dtype=float)
    sector_az = (azimuth_deg[None, :, None] + sector_offsets[None, None, :]) % 360.0
    b = bearing_deg[:, :, None]
    delta = np.abs(((b - sector_az + 180.0) % 360.0) - 180.0)
    best_delta = np.min(delta, axis=2)
    # Approximate horizontal pattern attenuation capped at 20 dB.
    attenuation = np.minimum(12.0 * (best_delta / 65.0) ** 2, 20.0)
    return -attenuation


def aggregate_heatmap(
    grid_points: np.ndarray,
    gnodeb_list: list[dict[str, Any]],
    calibration: dict[str, float] | None = None,
    use_hybrid: bool = False,
) -> dict[str, Any]:
    calibration = calibration or {}
    pathloss_offset_db = float(calibration.get("pathloss_offset_db", 0.0))
    interference_scale = float(calibration.get("interference_scale", 1.0))
    points = np.asarray(grid_points, dtype=float)
    if points.size == 0:
        return {"points": [], "rsrp": [], "rsrq": [], "sinr": [], "best_server": []}
    if not gnodeb_list:
        zeros = np.full(points.shape[0], -140.0)
        return {
            "points": points.tolist(),
            "rsrp": zeros.tolist(),
            "rsrq": np.full(points.shape[0], -30.0).tolist(),
            "sinr": np.full(points.shape[0], -20.0).tolist(),
            "best_server": ["none"] * points.shape[0],
        }

    gnb_ids = np.array([str(g["id"]) for g in gnodeb_list])
    gnb_latlon = np.array([[float(g["lat"]), float(g["lon"])] for g in gnodeb_list], dtype=float)
    gnb_height = np.array([float(g.get("height_m", 25.0)) for g in gnodeb_list], dtype=float)
    gnb_power = np.array([float(g.get("tx_power_dbm", 46.0)) for g in gnodeb_list], dtype=float)
    gnb_gain = np.array([float(g.get("antenna_gain_dbi", 15.0)) for g in gnodeb_list], dtype=float)
    gnb_freq = np.array([float(g.get("freq_ghz", 3.5)) for g in gnodeb_list], dtype=float)
    gnb_scenario = np.array([str(g.get("scenario", "UMa")) for g in gnodeb_list], dtype=str)
    gnb_path_loss_exp = np.array([float(g.get("path_loss_exponent", 4.0)) for g in gnodeb_list], dtype=float)
    gnb_shadow_std = np.array([float(g.get("shadow_std_db", 8.0)) for g in gnodeb_list], dtype=float)
    gnb_ref_d = np.array([float(g.get("reference_distance_m", 10.0)) for g in gnodeb_list], dtype=float)
    gnb_azimuth = np.array([float(g.get("azimuth", 0.0)) for g in gnodeb_list], dtype=float)
    neighbors = _neighbor_cells(gnb_ids, gnb_latlon)

    d2d = _haversine_2d(points, gnb_latlon)
    d3d = np.sqrt(d2d**2 + (gnb_height[None, :] - 1.5) ** 2)

    los_prob = los_probability(d2d, np.broadcast_to(gnb_scenario[None, :], d2d.shape))
    rng = np.random.default_rng(20260414)
    los_mask = rng.uniform(0.0, 1.0, size=d2d.shape) <= los_prob

    pathloss = compute_pathloss(
        freq_ghz=np.broadcast_to(gnb_freq[None, :], d2d.shape),
        d_2d_m=d2d,
        d_3d_m=d3d,
        h_bs_m=np.broadcast_to(gnb_height[None, :], d2d.shape),
        h_ut_m=np.full_like(d2d, 1.5),
        is_los=los_mask,
        scenario=np.broadcast_to(gnb_scenario[None, :], d2d.shape),
        path_loss_exponent=np.broadcast_to(gnb_path_loss_exp[None, :], d2d.shape),
        shadow_std_db=np.broadcast_to(gnb_shadow_std[None, :], d2d.shape),
        reference_distance_m=np.broadcast_to(gnb_ref_d[None, :], d2d.shape),
        random_seed=20260414,
    )

    bearing = _bearing_deg(points, gnb_latlon)
    sector_gain = _sector_gain_db(bearing, gnb_azimuth)
    effective_pathloss = pathloss - sector_gain
    effective_pathloss = effective_pathloss + pathloss_offset_db
    rsrp_matrix = compute_rsrp(
        tx_power_dbm=np.broadcast_to(gnb_power[None, :], d2d.shape),
        pathloss_db=effective_pathloss,
        antenna_gain_dbi=np.broadcast_to(gnb_gain[None, :], d2d.shape),
    )
    best_idx = np.argmax(rsrp_matrix, axis=1)
    row_idx = np.arange(points.shape[0])

    if rsrp_matrix.shape[1] >= 2:
        top2_idx = np.argpartition(rsrp_matrix, -2, axis=1)[:, -2:]
        top2_vals = np.take_along_axis(rsrp_matrix, top2_idx, axis=1)
        strongest = np.max(top2_vals, axis=1)
        second = np.min(top2_vals, axis=1)
        handover_zone = (strongest - second) < 3.0
    else:
        handover_zone = np.zeros(points.shape[0], dtype=bool)

    rsrp_serving = rsrp_matrix[row_idx, best_idx]
    if use_hybrid and hybrid_corrector.ready:
        best_d2d = d2d[row_idx, best_idx]
        tower_density = np.sum(d2d <= 1000.0, axis=1).astype(float)
        freq_band = gnb_freq[best_idx]
        # Online inference defaults for non-observed QoE fields.
        features = {
            "physics_predicted_rsrp": rsrp_serving,
            "distance_to_tower": best_d2d,
            "tower_density": tower_density,
            "frequency_band": freq_band,
            "building_height_mean": np.zeros_like(rsrp_serving),
            "ue_speed": np.zeros_like(rsrp_serving),
            "rsrq": np.full_like(rsrp_serving, -14.0),
            "snr": np.full_like(rsrp_serving, 5.0),
        }
        rsrp_serving = hybrid_corrector.correct_rsrp(features)
    rsrp_serving = np.clip(rsrp_serving, -140.0, -40.0)

    rsrp_mw = 10.0 ** (rsrp_matrix / 10.0)
    total_mw = np.sum(rsrp_mw, axis=1)
    serving_mw = rsrp_mw[row_idx, best_idx]
    interferers_mw = np.maximum((total_mw - serving_mw) * interference_scale, 1e-12)
    sinr = compute_sinr(rsrp_serving, 10.0 * np.log10(interferers_mw))

    rssi_mw = total_mw + (10.0 ** (-100.0 / 10.0))
    rssi_dbm = 10.0 * np.log10(rssi_mw)
    rsrq = compute_rsrq(rsrp_serving, rssi_dbm)

    return {
        "points": points.tolist(),
        "rsrp": rsrp_serving.tolist(),
        "rsrq": rsrq.tolist(),
        "sinr": sinr.tolist(),
        "best_server": gnb_ids[best_idx].tolist(),
        "neighbor_cells": neighbors,
        "handover_zone": handover_zone.tolist(),
    }
