from __future__ import annotations

from typing import Any

import httpx


def mock_send_scenario_to_free5gc(project_id: str, scenario: dict[str, Any]) -> dict[str, Any]:
    antenna_count = len(scenario.get("antenna_layout", []))
    base_success = max(85.0, 98.0 - antenna_count * 0.5)
    return {
        "mode": "mock",
        "session_success_rate": round(base_success, 2),
        "throughput_mbps": round(40.0 + antenna_count * 2.2, 2),
        "latency_ms": round(max(8.0, 35.0 - antenna_count * 0.8), 2),
        "handover_success_rate": round(max(80.0, 97.0 - antenna_count * 0.4), 2),
    }


def _real_free5gc_exchange(
    scenario: dict[str, Any],
    free5gc_kpi_url: str,
    ueransim_config_url: str,
    ueransim_control_url: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    payload = {
        "scenario_name": scenario.get("scenario_name"),
        "antenna_layout": scenario.get("antenna_layout", []),
        "ue_traffic_profiles": scenario.get("ue_traffic_profiles", []),
        "network_slicing": scenario.get("network_slicing", {"embb": 0.6, "urllc": 0.25, "mmtc": 0.15}),
        "mobility_patterns": scenario.get("mobility_patterns", {}),
    }
    with httpx.Client(timeout=timeout_seconds) as client:
        config_resp = client.post(ueransim_config_url, json=payload)
        config_resp.raise_for_status()
        control_resp = client.post(ueransim_control_url, json={"action": "restart"})
        control_resp.raise_for_status()
        kpi_resp = client.get(free5gc_kpi_url)
        kpi_resp.raise_for_status()
        kpi = kpi_resp.json()

    return {
        "mode": "real",
        "session_success_rate": float(kpi.get("session_success_rate", 0.0)),
        "throughput_mbps": float(kpi.get("throughput_mbps", 0.0)),
        "latency_ms": float(kpi.get("latency_ms", 0.0)),
        "handover_success_rate": float(kpi.get("handover_success_rate", 0.0)),
    }


def send_scenario_to_free5gc(
    project_id: str,
    scenario: dict[str, Any],
    mode: str,
    free5gc_kpi_url: str,
    ueransim_config_url: str,
    ueransim_control_url: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    if mode == "mock":
        return mock_send_scenario_to_free5gc(project_id, scenario)

    if mode == "real":
        return _real_free5gc_exchange(
            scenario=scenario,
            free5gc_kpi_url=free5gc_kpi_url,
            ueransim_config_url=ueransim_config_url,
            ueransim_control_url=ueransim_control_url,
            timeout_seconds=timeout_seconds,
        )

    try:
        return _real_free5gc_exchange(
            scenario=scenario,
            free5gc_kpi_url=free5gc_kpi_url,
            ueransim_config_url=ueransim_config_url,
            ueransim_control_url=ueransim_control_url,
            timeout_seconds=timeout_seconds,
        )
    except Exception:
        return mock_send_scenario_to_free5gc(project_id, scenario)
