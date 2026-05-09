import { apiClient } from "./client";

export type CreateGnbPayload = {
  project_id: string;
  lat: number;
  lon: number;
  height: number;
  frequency_band: string;
  tx_power_dbm: number;
  antenna_gain_dbi: number;
  azimuth?: number;
  tilt?: number;
  environment?: "urban" | "dense_urban" | "suburban" | "rural";
  cell_type?: "macro" | "micro";
};

export type SimulationRfPayload = {
  project_id: string;
  gnb_ids?: string[];
  use_hybrid?: boolean;
  threshold_dbm?: number;
  resolution_m?: number;
  async_mode?: boolean;
  environment?: "urban" | "dense_urban" | "suburban" | "rural";
  cell_type?: "macro" | "micro";
};

export type SimulationEnvironmentPayload = {
  environment: "urban" | "dense_urban" | "suburban" | "rural";
  cell_type: "macro" | "micro";
  scenario_id: string;
};

export type SimulationRfResponse = {
  status: string;
  run_id: string;
  heatmap_geojson: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      geometry: { type: "Point"; coordinates: [number, number] };
      properties: {
        rsrp_dbm: number;
        rsrq_db: number;
        sinr_db: number;
        serving_gnb_id: string;
      };
    }>;
  };
  coverage_holes_geojson: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      geometry: { type: "Point"; coordinates: [number, number] };
      properties: { rsrp_dbm: number; threshold_dbm: number };
    }>;
  };
  coverage_stats: Record<string, number>;
  interference_matrix: { cells: string[]; matrix: number[][]; max_interference_ratio?: number };
};

export async function createGnb(payload: CreateGnbPayload) {
  const response = await apiClient.post("/api/v1/gnb", payload);
  return response.data as {
    id: string;
    project_id: string;
    lat: number;
    lon: number;
    height: number;
    frequency_band: string;
    tx_power_dbm: number;
    antenna_gain_dbi: number;
  };
}

export async function runRfCoverage(payload: SimulationRfPayload) {
  console.log('RF COVERAGE PAYLOAD:', JSON.stringify(payload, null, 2));
  const response = await apiClient.post<SimulationRfResponse>("/api/v1/simulation/rf-coverage", payload);
  return response.data;
}

export async function setSimulationEnvironment(payload: SimulationEnvironmentPayload) {
  const response = await apiClient.post("/api/v1/simulation/environment", payload);
  return response.data as {
    status: string;
    environment: string;
    cell_type: string;
    scenario_id: string;
    parameters: { path_loss_exponent: number; shadow_std_db: number; reference_distance_m: number; scenario: string };
    updated_at: string;
  };
}
