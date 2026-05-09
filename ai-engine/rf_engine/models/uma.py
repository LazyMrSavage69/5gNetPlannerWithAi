from __future__ import annotations

import numpy as np


def uma_pathloss(
    freq_ghz: np.ndarray,
    d_3d_m: np.ndarray,
    h_ut_m: np.ndarray,
    is_los: np.ndarray,
    shadow_noise: np.ndarray,
) -> np.ndarray:
    d_3d = np.clip(d_3d_m, 10.0, 5000.0)
    fc = np.clip(freq_ghz, 0.5, 100.0)
    h_ut = np.clip(h_ut_m, 1.5, 22.5)

    correction_db = 5.0
    pl_los = 28.0 + 22.0 * np.log10(d_3d) + 20.0 * np.log10(fc) + correction_db
    pl_nlos = (
        13.54 + 39.08 * np.log10(d_3d) + 20.0 * np.log10(fc) - 0.6 * (h_ut - 1.5) + correction_db
    )
    pl_nlos = np.maximum(pl_los, pl_nlos)
    base = np.where(is_los, pl_los, pl_nlos)
    return base + shadow_noise
