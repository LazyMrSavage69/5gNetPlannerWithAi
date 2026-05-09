import { apiClient } from "./client";

export type LiveKpi = {
  gnodeb_id: string;
  rsrp: number;
  rsrq: number;
  sinr: number;
  throughput_mbps: number;
  handover_count: number;
  connected_ues: number;
  timestamp: string;
};

export async function getLiveKpi(gnodebId: string) {
  const response = await apiClient.get<LiveKpi>(`/api/v1/kpi/live/${gnodebId}`);
  return response.data;
}

