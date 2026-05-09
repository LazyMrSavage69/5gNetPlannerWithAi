import { apiClient } from "./client";

export type DigitalTwinKpiPoint = {
  t: number;
  throughput_mbps: number;
  latency_ms: number;
  avg_cell_load: number;
  coverage_pct: number;
  avg_sinr_db: number;
  handovers: number;
  traffic_factor: number;
};

export async function runDigitalTwinSimulation(
  projectId: string,
  scenarioName: string,
  steps: number,
  ueCount: number,
  mobilityModel: "random_waypoint" | "grid"
) {
  const response = await apiClient.post(`/api/v1/digital-twin/simulate/${projectId}`, null, {
    params: {
      scenario_name: scenarioName,
      steps,
      ue_count: ueCount,
      mobility_model: mobilityModel,
    },
  });
  return response.data as { status: string; summary: Record<string, number> };
}

export async function getDigitalTwinSeries(projectId: string, scenarioName: string) {
  const response = await apiClient.get(`/api/v1/digital-twin/timeseries/${projectId}`, {
    params: { scenario_name: scenarioName },
  });
  return response.data as {
    project_id: string;
    scenario_name: string;
    kpi_series: DigitalTwinKpiPoint[];
    summary: Record<string, number>;
    free5gc_mock_kpi: Record<string, number>;
  };
}

export async function getDigitalTwinHeatmap(projectId: string, t: number, scenarioName: string) {
  const response = await apiClient.get(`/api/v1/digital-twin/heatmap/${projectId}`, {
    params: { t, scenario_name: scenarioName },
  });
  return response.data as {
    project_id: string;
    scenario_name: string;
    t: number;
    heatmap: {
      points: [number, number][];
      rsrp: number[];
      rsrq: number[];
      sinr: number[];
    };
    ues: { positions: [number, number][]; best_server: string[] };
  };
}
