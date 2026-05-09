import { apiClient } from "./client";

export interface BuildingFeature {
  id: string;
  footprint: number[][];  // [[lon,lat], [lon,lat], ...]
  height_m: number;
  osm_id?: number;
  building_type?: string;
}

export interface BBoxRequest {
  lat_min: number;
  lat_max: number;
  lon_min: number;
  lon_max: number;
}

export interface FetchBuildingsResponse {
  buildings_fetched: number;
  duration_seconds: number;
  bbox_area_km2: number;
  message?: string;
}

export interface GetBuildingsResponse {
  project_id: string;
  buildings: BuildingFeature[];
  total_count: number;
}

export async function fetchBuildings(projectId: string, bbox: BBoxRequest): Promise<FetchBuildingsResponse> {
  const response = await apiClient.post(`/api/v1/projects/${projectId}/fetch-buildings`, bbox);
  return response.data;
}

export async function getProjectBuildings(projectId: string): Promise<GetBuildingsResponse> {
  const response = await apiClient.get(`/api/v1/projects/${projectId}/buildings`);
  return response.data;
}
