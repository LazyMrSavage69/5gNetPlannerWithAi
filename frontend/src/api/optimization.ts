import { apiClient } from "./client";

export type OptimizePlacementPayload = {
  project_id: string;
  coverage_target_pct: number;
  max_gnb_count: number;
  threshold_dbm?: number;
  resolution_m?: number;
};

export type OptimizePlacementResponse = {
  status: string;
  suggestions: Array<{
    suggested_lat: number;
    suggested_lon: number;
    expected_coverage_gain_pct: number;
    suggested_tx_power_dbm: number;
    suggested_antenna_gain_dbi: number;
    suggested_height_m: number;
  }>;
};

export async function optimizePlacement(payload: OptimizePlacementPayload) {
  const response = await apiClient.post<OptimizePlacementResponse>("/api/v1/optimization/placement", payload);
  return response.data;
}
