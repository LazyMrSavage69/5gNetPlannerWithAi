import { apiClient } from "./client";

export type CoverageStats = {
  rsrp_above_minus70_pct?: number;
  rsrp_above_minus85_pct?: number;
  rsrp_above_minus100_pct?: number;
  avg_sinr_db?: number;
  median_rsrp_dbm?: number;
  mean_rsrp?: number;
  median_sinr?: number;
  pct_above_minus80dbm?: number;
  pct_above_minus90dbm?: number;
  pct_above_minus100dbm?: number;
  throughput_estimate_mbps?: number;
  handover_zones?: number;
};

export type CoverageMetric = "RSRP" | "RSRQ" | "SINR" | "Throughput";

export type HeatmapResponse = {
  metric: CoverageMetric;
  points: [number, number][];
  values: number[];
  stats: Record<string, number | null>;
  page: number;
  page_size: number;
  total_points: number;
};

export async function triggerCoverageCompute(
  projectId: string,
  planIds: string[],
  gridResolutionM = 10,
) {
  const response = await apiClient.post(`/api/v1/coverage/compute/${projectId}`, {
    plan_ids: planIds,
    grid_resolution_m: gridResolutionM,
  });
  return response.data as { task_id: string; status: string };
}

export async function getCoverageTaskStatus(taskId: string) {
  const response = await apiClient.get(`/api/v1/coverage/status/${taskId}`);
  return response.data as { status: string; result: CoverageStats | null };
}

export async function getCoverageHeatmap(projectId: string, metric: CoverageMetric, page = 1, pageSize = 20000) {
  const response = await apiClient.get<HeatmapResponse>(`/api/v1/coverage/heatmap/${projectId}`, {
    params: { metric, page, page_size: pageSize },
  });
  return response.data;
}
