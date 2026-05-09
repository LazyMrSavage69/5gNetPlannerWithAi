export type User = {
  id: string;
  email: string;
  created_at: string;
};

export type TokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: string;
};

export type Project = {
  id: string;
  user_id: string;
  city_name: string;
  status?: string;
  created_at: string;
  bbox_lat_min?: number;
  bbox_lat_max?: number;
  bbox_lon_min?: number;
  bbox_lon_max?: number;
};

export type GNodeBPlan = {
  id: string;
  project_id: string;
  height_m: number;
  azimuth: number;
  tilt: number;
  tx_power_dbm: number;
  antenna_gain_dbi?: number;
  frequency_band?: string;
  status: string;
  created_at: string;
  latitude?: number;
  longitude?: number;
};

export type ScenarioComparisonRow = {
  scenario: string;
  coverage_pct: number;
  avg_sinr_db: number;
  antenna_count: number;
  cost_estimation: number;
};
