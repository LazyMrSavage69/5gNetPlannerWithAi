from __future__ import annotations

import numpy as np

from rf_engine.models.uma import uma_pathloss
from rf_engine.models.umi import umi_pathloss


def los_probability(d_2d_m: np.ndarray | float, scenario: np.ndarray | str) -> np.ndarray:
    d = np.asarray(d_2d_m, dtype=float)
    scenario_arr = np.asarray(scenario, dtype=str)
    scenario_arr = np.broadcast_to(scenario_arr, d.shape)

    p_umi = np.where(
        d <= 18.0,
        1.0,
        (18.0 / np.maximum(d, 18.000001))
        + np.exp(-d / 36.0) * (1.0 - 18.0 / np.maximum(d, 18.000001)),
    )
    p_uma = np.where(
        d <= 18.0,
        1.0,
        (18.0 / np.maximum(d, 18.000001))
        + np.exp(-d / 63.0) * (1.0 - 18.0 / np.maximum(d, 18.000001)),
    )
    return np.where(scenario_arr == "UMi", p_umi, p_uma)


def compute_pathloss(
    freq_ghz: float | np.ndarray,
    d_2d_m: float | np.ndarray,
    d_3d_m: float | np.ndarray,
    h_bs_m: float | np.ndarray,
    h_ut_m: float | np.ndarray,
    is_los: bool | np.ndarray,
    scenario: str | np.ndarray,
    path_loss_exponent: float | np.ndarray | None = None,
    shadow_std_db: float | np.ndarray | None = None,
    reference_distance_m: float | np.ndarray | None = None,
    random_seed: int = 42,
) -> np.ndarray:
    freq = np.asarray(freq_ghz, dtype=float)
    d2d = np.asarray(d_2d_m, dtype=float)
    d3d = np.asarray(d_3d_m, dtype=float)
    _hbs = np.asarray(h_bs_m, dtype=float)
    hut = np.asarray(h_ut_m, dtype=float)
    los = np.asarray(is_los, dtype=bool)
    scenario_arr = np.asarray(scenario, dtype=str)

    out_shape = np.broadcast(d2d, d3d, freq, hut, los, scenario_arr).shape
    freq = np.broadcast_to(freq, out_shape)
    d2d = np.broadcast_to(d2d, out_shape)
    d3d = np.broadcast_to(d3d, out_shape)
    hut = np.broadcast_to(hut, out_shape)
    los = np.broadcast_to(los, out_shape)
    scenario_arr = np.broadcast_to(scenario_arr, out_shape)

    sigma_default = np.where(los, 4.0, np.where(scenario_arr == "UMi", 7.82, np.where(scenario_arr == "Rural", 6.0, 7.0)))
    if shadow_std_db is None:
        sigma = sigma_default
    else:
        sigma = np.broadcast_to(np.asarray(shadow_std_db, dtype=float), out_shape)
    rng = np.random.default_rng(random_seed)
    shadow_noise = rng.normal(0.0, sigma, size=out_shape)

    pl_uma = uma_pathloss(freq, d3d, hut, los, shadow_noise)
    pl_umi = umi_pathloss(freq, d3d, hut, los, shadow_noise)
    pl_base = np.where(scenario_arr == "UMi", pl_umi, pl_uma)

    is_suburban = scenario_arr == "Suburban"
    is_rural = scenario_arr == "Rural"
    if not np.any(is_suburban | is_rural):
        return pl_base

    ref_d = np.broadcast_to(
        np.asarray(reference_distance_m if reference_distance_m is not None else 10.0, dtype=float),
        out_shape,
    )
    exponent = np.broadcast_to(
        np.asarray(path_loss_exponent if path_loss_exponent is not None else 4.0, dtype=float),
        out_shape,
    )
    fspl_ref = 32.4 + 20.0 * np.log10(np.maximum(freq, 0.1)) + 20.0 * np.log10(np.maximum(ref_d, 1.0) / 1000.0)
    pl_cost = fspl_ref + 10.0 * exponent * np.log10(np.maximum(d3d, ref_d) / np.maximum(ref_d, 1.0)) + shadow_noise

    return np.where(is_suburban | is_rural, pl_cost, pl_base)
