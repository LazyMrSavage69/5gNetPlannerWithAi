import { apiClient } from "./client";
import { GNodeBPlan } from "../types";

export type CreateGNodeBInput = {
  location_wkt: string;
  height_m: number;
  azimuth: number;
  tilt: number;
  tx_power_dbm: number;
  antenna_gain_dbi?: number;
  frequency_band?: string;
  status?: string;
};

export async function listGNodeBs(projectId: string): Promise<GNodeBPlan[]> {
  const response = await apiClient.get<GNodeBPlan[]>(
    `/api/v1/gnodeb_plans/${projectId}/list`
  );
  return response.data;
}

export async function createGNodeB(
  projectId: string,
  payload: CreateGNodeBInput
): Promise<GNodeBPlan> {
  const response = await apiClient.post<GNodeBPlan>(
    `/api/v1/gnodeb_plans/${projectId}`,
    payload
  );
  return response.data;
}

export async function deleteGNodeB(planId: string): Promise<void> {
  await apiClient.delete(`/api/v1/gnodeb_plans/${planId}`);
}
