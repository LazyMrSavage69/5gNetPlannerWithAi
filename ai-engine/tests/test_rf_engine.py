from __future__ import annotations

import numpy as np

from rf_engine.aggregator import aggregate_heatmap, compute_rsrp, compute_sinr
from rf_engine.grid import generate_coverage_grid
from rf_engine.models.pathloss import compute_pathloss, los_probability


def test_uma_los_pathloss_reference():
    pl = compute_pathloss(
        freq_ghz=3.5,
        d_2d_m=100.0,
        d_3d_m=100.0,
        h_bs_m=25.0,
        h_ut_m=1.5,
        is_los=True,
        scenario="UMa",
        random_seed=0,
    )
    assert 86.0 <= float(pl) <= 90.0


def test_uma_nlos_ge_los():
    los = compute_pathloss(3.5, 500.0, 500.0, 25.0, 1.5, True, "UMa", random_seed=0)
    nlos = compute_pathloss(3.5, 500.0, 500.0, 25.0, 1.5, False, "UMa", random_seed=0)
    assert float(nlos) >= float(los)


def test_umi_los_vs_nlos():
    los = compute_pathloss(3.5, 200.0, 200.0, 10.0, 1.5, True, "UMi", random_seed=1)
    nlos = compute_pathloss(3.5, 200.0, 200.0, 10.0, 1.5, False, "UMi", random_seed=1)
    assert float(nlos) >= float(los)


def test_los_probability_boundaries():
    assert np.isclose(float(los_probability(18.0, "UMa")), 1.0)
    assert float(los_probability(1000.0, "UMa")) < 0.1


def test_rsrp_formula():
    rsrp = compute_rsrp(tx_power_dbm=46.0, pathloss_db=120.0, antenna_gain_dbi=15.0, cable_loss_db=2.0)
    assert np.isclose(float(rsrp), -61.0)


def test_sinr_equal_interferer_is_negative():
    sinr = compute_sinr(rsrp_serving=-80.0, rsrp_interferers=[-80.0], noise_power_dbm=-120.0)
    assert float(sinr) < 0.0


def test_grid_generator_1km_square():
    bbox = {"min_lat": 48.85, "max_lat": 48.859, "min_lon": 2.34, "max_lon": 2.354}
    grid = generate_coverage_grid(bbox=bbox, resolution_m=100.0)
    assert 95 <= grid.shape[0] <= 105


def test_aggregator_pipeline_ranges():
    lats = np.linspace(48.85, 48.86, 10)
    lons = np.linspace(2.34, 2.35, 10)
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    points = np.column_stack((lat_grid.reshape(-1), lon_grid.reshape(-1)))

    gnodebs = [
        {
            "id": "g1",
            "lat": 48.855,
            "lon": 2.345,
            "height_m": 25.0,
            "tx_power_dbm": 46.0,
            "azimuth": 0.0,
            "tilt": -4.0,
            "freq_ghz": 3.5,
            "scenario": "UMa",
        },
        {
            "id": "g2",
            "lat": 48.857,
            "lon": 2.348,
            "height_m": 25.0,
            "tx_power_dbm": 46.0,
            "azimuth": 120.0,
            "tilt": -3.0,
            "freq_ghz": 3.5,
            "scenario": "UMi",
        },
    ]

    result = aggregate_heatmap(points, gnodebs)
    rsrp = np.asarray(result["rsrp"], dtype=float)
    assert rsrp.shape[0] == 100
    assert np.all(rsrp >= -130.0)
    assert np.all(rsrp <= -40.0)
    assert "neighbor_cells" in result
    assert isinstance(result["neighbor_cells"], dict)


def test_uma_los_reference_3gpp_tr38901_midrange():
    pl = compute_pathloss(
        freq_ghz=3.5,
        d_2d_m=300.0,
        d_3d_m=300.0,
        h_bs_m=25.0,
        h_ut_m=1.5,
        is_los=True,
        scenario="UMa",
        random_seed=7,
    )
    assert 93.0 <= float(pl) <= 100.0


def test_uma_nlos_reference_3gpp_tr38901_midrange():
    pl = compute_pathloss(
        freq_ghz=3.5,
        d_2d_m=300.0,
        d_3d_m=300.0,
        h_bs_m=25.0,
        h_ut_m=1.5,
        is_los=False,
        scenario="UMa",
        random_seed=7,
    )
    assert 100.0 <= float(pl) <= 128.0


def test_umi_los_reference_3gpp_tr38901_midrange():
    pl = compute_pathloss(
        freq_ghz=3.5,
        d_2d_m=150.0,
        d_3d_m=150.0,
        h_bs_m=10.0,
        h_ut_m=1.5,
        is_los=True,
        scenario="UMi",
        random_seed=9,
    )
    assert 85.0 <= float(pl) <= 92.0


def test_umi_nlos_reference_3gpp_tr38901_midrange():
    pl = compute_pathloss(
        freq_ghz=3.5,
        d_2d_m=150.0,
        d_3d_m=150.0,
        h_bs_m=10.0,
        h_ut_m=1.5,
        is_los=False,
        scenario="UMi",
        random_seed=9,
    )
    assert 100.0 <= float(pl) <= 120.0
