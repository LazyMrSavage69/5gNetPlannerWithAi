import { apiClient } from "./client";
import { Project } from "../types";

export type CreateProjectInput = {
  city_name: string;
  bbox_wkt: string;
};

export async function listProjects(): Promise<Project[]> {
  const response = await apiClient.get<Project[]>("/api/v1/projects");
  return response.data;
}

export async function createProject(payload: CreateProjectInput): Promise<Project> {
  const response = await apiClient.post<Project>("/api/v1/projects", payload);
  return response.data;
}

export async function getProject(projectId: string): Promise<Project> {
  const response = await apiClient.get<Project>(`/api/v1/projects/${projectId}`);
  return response.data;
}

export async function downloadProjectReportPdf(projectId: string): Promise<Blob> {
  const response = await apiClient.get(`/api/v1/projects/${projectId}/report.pdf`, {
    responseType: "blob",
  });
  return response.data as Blob;
}
