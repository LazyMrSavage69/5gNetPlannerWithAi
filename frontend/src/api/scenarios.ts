import { apiClient } from "./client";
import { ScenarioComparisonRow } from "../types";

export type ScenarioPayload = {
  id: string;
  scenario_name: string;
  antenna_layout: Array<Record<string, unknown>>;
  kpi_results: Record<string, number>;
  heatmap_output: {
    points: [number, number][];
    rsrp: number[];
    rsrq: number[];
    sinr: number[];
  };
  created_at: string;
};

export async function generateScenarios(projectId: string): Promise<{ status: string; scenarios: string[] }> {
  const response = await apiClient.post(`/api/v1/scenarios/generate/${projectId}`);
  return response.data;
}

export async function listScenarios(projectId: string): Promise<{ project_id: string; scenarios: ScenarioPayload[] }> {
  const response = await apiClient.get(`/api/v1/scenarios/${projectId}`);
  return response.data;
}

export async function compareScenarios(projectId: string): Promise<{ project_id: string; comparison: ScenarioComparisonRow[] }> {
  const response = await apiClient.get(`/api/v1/scenarios/compare/${projectId}`);
  return response.data;
}
