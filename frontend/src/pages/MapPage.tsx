import { useEffect, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { Cartesian3 } from "cesium";

import { getCoverageHeatmap, getCoverageTaskStatus, triggerCoverageCompute, type CoverageMetric, type CoverageStats } from "../api/coverage";
import { getDigitalTwinHeatmap, getDigitalTwinSeries, runDigitalTwinSimulation, type DigitalTwinKpiPoint } from "../api/digitalTwin";
import { getProject } from "../api/projects";
import { getProjectBuildings, type BuildingFeature } from "../api/buildings";
import { KPIDashboard } from "../components/KPIDashboard";
import { CesiumViewer } from "../components/Map3D/CesiumViewer";
import { CesiumErrorBoundary } from "../components/Map3D/CesiumErrorBoundary";
import { Sidebar } from "../components/Layout/Sidebar";
import { Modal } from "../components/UI/Modal";
import { Input } from "../components/UI/Input";
import { Button } from "../components/UI/Button";
import { useGNodeBs } from "../hooks/useGNodeBs";
import { useMapStore } from "../store/mapStore";
import { useAuthStore } from "../store/authStore";
import { useState, useCallback } from "react";
import { createGnb, runRfCoverage } from "../api/simulationRf";
import { setSimulationEnvironment } from "../api/simulationRf";
import { optimizePlacement } from "../api/optimization";
import { getLiveKpi, type LiveKpi } from "../api/kpi";
import { generatePDFReport } from "../utils/generatePDF";
import { twin5gFixture } from "../fixtures/twin5gFixture";
import { useToast } from "../hooks/useToast";

type MapMode = "idle" | "place_gnodeb" | "place_ue";

interface UEData {
  id: string;
  latitude: number;
  longitude: number;
  connected_gnodeb_id: string | null;
  rsrp: number;
  rsrq: number;
  sinr: number;
  throughput_mbps: number;
}

export function MapPage() {
  const params = useParams();
  const projectId = params.projectId as string;
  const user = useAuthStore((state) => state.user);
  const { toast } = useToast();
  const setActiveProject = useMapStore((state) => state.setActiveProject);
  const placedPlans = useMapStore((state) => state.placedGNodeBs);
  const setPlacedPlans = useMapStore((state) => state.setPlacedGNodeBs);
  const addPlacedPlan = useMapStore((state) => state.addPlacedGNodeB);
  const removePlacedPlan = useMapStore((state) => state.removePlacedGNodeB);
  const setCesiumViewer = useMapStore((state) => state.setCesiumViewer);
  const cesiumViewer = useMapStore((state) => state.cesiumViewer);
  const selectedGNodeB = useMapStore((state) => state.selectedGNodeB);
  const setSelectedGNodeB = useMapStore((state) => state.setSelectedGNodeB);
  const [coverageTaskId, setCoverageTaskId] = useState<string | null>(null);
  const [coverageStats, setCoverageStats] = useState<CoverageStats | null>(null);
  const [interferenceMatrix, setInterferenceMatrix] = useState<{ cells: string[]; matrix: number[][]; max_interference_ratio?: number } | null>(null);
  const [heatmapData, setHeatmapData] = useState<{ points: [number, number][]; values: number[]; serving_gnb_ids?: string[] } | null>(null);
  const [coverageHoles, setCoverageHoles] = useState<[number, number][]>([]);
  const [thresholdDbm, setThresholdDbm] = useState(-80);
  const [heatmapMetric, setHeatmapMetric] = useState<CoverageMetric>("RSRP");
  const [heatmapVisible, setHeatmapVisible] = useState(true);
  const heatmapOpacity = useMapStore((state) => state.heatmapOpacity);
  const setHeatmapOpacity = useMapStore((state) => state.setHeatmapOpacity);
  const [gridResolutionM, setGridResolutionM] = useState(30);
  const [coverageProgressPct, setCoverageProgressPct] = useState(0);
  const [coveragePending, setCoveragePending] = useState(false);
  const [coverageStatusText, setCoverageStatusText] = useState("IDLE");
  const [dynamicPending, setDynamicPending] = useState(false);
  const [optimizePending, setOptimizePending] = useState(false);
  const [suggestedSites, setSuggestedSites] = useState<Array<{ lat: number; lon: number; gainPct: number }>>([]);
  const [kpiSeries, setKpiSeries] = useState<DigitalTwinKpiPoint[]>([]);
  const [currentStep, setCurrentStep] = useState(0);
  const [totalSteps, setTotalSteps] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [uePositions, setUePositions] = useState<[number, number][]>([]);
  const [showUes, setShowUes] = useState(true);
  const [mapError, setMapError] = useState<string | null>(null);
  const [buildings, setBuildings] = useState<BuildingFeature[]>([]);
  const [showBuildings, setShowBuildings] = useState(true);
    const [simulationHistory, setSimulationHistory] = useState<Array<{
    created_at: string;
    mean_rsrp?: number;
    pct_above_minus80dbm?: number;
    mean_throughput_mbps?: number;
  }>>([]);
  const [placeModalOpen, setPlaceModalOpen] = useState(false);
  const [clickedPosition, setClickedPosition] = useState<{ lat: number; lon: number } | null>(null);
  const [placementLoading, setPlacementLoading] = useState(false);
  const [environment, setEnvironment] = useState<"urban" | "dense_urban" | "suburban" | "rural">("urban");
  const [cellType, setCellType] = useState<"macro" | "micro">("macro");
  const [heatmapMode, setHeatmapMode] = useState<"radial" | "hex">("radial");
  const [cellRadiusM, setCellRadiusM] = useState(1200);
  const [ueCount, setUeCount] = useState<number>(twin5gFixture.defaultUeCount);
  const [liveKpis, setLiveKpis] = useState<Record<string, LiveKpi>>({});
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => localStorage.getItem("map.sidebar.collapsed") === "1");
  const [sidebarWidth, setSidebarWidth] = useState(() => Number(localStorage.getItem("map.sidebar.width") || 320));
  const [isResizing, setIsResizing] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [mapMode, setMapMode] = useState<MapMode>("idle");
  const [ueList, setUeList] = useState<UEData[]>([]);
  const [selectedUE, setSelectedUE] = useState<UEData | null>(null);
  const [pendingZoomToGnb, setPendingZoomToGnb] = useState<{ id: string; lat: number; lon: number } | null>(null);
  const [reportColumns, setReportColumns] = useState<Record<string, boolean>>({
    surface_km2: true,
    covered_area_pct: true,
    focus_zone_pct: true,
    computation_zone_pct: true,
    site: true,
    transmitter: true,
    active_status: true,
    dx: false,
    dy: false,
    polarisation: false,
    antenna: false,
    height_m: true,
    azimuth_deg: true,
    mechanical_downtilt_deg: true,
  });
  const [placementForm, setPlacementForm] = useState({
    height: 25,
    frequency_band: "n78",
    tx_power_dbm: 46,
    antenna_gain_dbi: 15,
    azimuth: 0,
    tilt: -4,
  });
  const projectQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => getProject(projectId),
    enabled: !!projectId,
  });

  const { listQuery, deleteMutation } = useGNodeBs(projectId);

  const buildingsQuery = useQuery({
    queryKey: ["buildings", projectId],
    queryFn: () => getProjectBuildings(projectId),
    enabled: !!projectId,
  });

  useEffect(() => {
    if (projectQuery.data) {
      setActiveProject(projectQuery.data);
    }
  }, [projectQuery.data, setActiveProject]);

  useEffect(() => {
    if (buildingsQuery.data) {
      setBuildings(buildingsQuery.data.buildings);
    }
  }, [buildingsQuery.data]);

  useEffect(() => {
    if (listQuery.data) {
      const currentPlans = useMapStore.getState().placedGNodeBs;
      
      const withCoordinates = listQuery.data.map((item) => {
        const cached = currentPlans.find((cachedPlan) => cachedPlan.id === item.id);
        // If we have cached coordinates, use them; otherwise, the backend might have them
        const latitude = cached?.latitude ?? item.latitude;
        const longitude = cached?.longitude ?? item.longitude;
        
        
        return {
          ...item,
          latitude,
          longitude,
        };
      }).filter(plan => plan.latitude !== undefined && plan.longitude !== undefined);
      
      setPlacedPlans(withCoordinates);
      
      if (!selectedGNodeB && withCoordinates.length > 0) {
        setSelectedGNodeB(withCoordinates[0].id);
      }
    }
  }, [listQuery.data, setPlacedPlans, selectedGNodeB, setSelectedGNodeB]);

  useEffect(() => {
    localStorage.setItem("map.sidebar.width", String(Math.min(520, Math.max(220, sidebarWidth))));
  }, [sidebarWidth]);

  useEffect(() => {
    localStorage.setItem("map.sidebar.collapsed", sidebarCollapsed ? "1" : "0");
  }, [sidebarCollapsed]);

  useEffect(() => {
    if (!isResizing) return;
    const onMove = (event: MouseEvent) => {
      setSidebarWidth(event.clientX);
    };
    const onUp = () => setIsResizing(false);
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [isResizing]);

  useEffect(() => {
    const timer = setInterval(async () => {
      if (placedPlans.length === 0) return;
      const entries = await Promise.all(
        placedPlans.map(async (plan) => {
          try {
            const live = await getLiveKpi(plan.id);
            return [plan.id, live] as const;
          } catch {
            return null;
          }
        }),
      );
      const next: Record<string, LiveKpi> = {};
      entries.forEach((entry) => {
        if (entry) next[entry[0]] = entry[1];
      });
      setLiveKpis(next);
    }, 2500);
    return () => clearInterval(timer);
  }, [placedPlans]);

  const findNearestGnodeb = useCallback((lat: number, lon: number) => {
    if (!placedPlans.length) return null;
    return placedPlans.reduce((nearest, gnb) => {
      if (!gnb.latitude || !gnb.longitude) return nearest;
      const d = Math.sqrt((gnb.latitude - lat) ** 2 + (gnb.longitude - lon) ** 2);
      if (!nearest.latitude || !nearest.longitude) return gnb;
      const nd = Math.sqrt((nearest.latitude - lat) ** 2 + (nearest.longitude - lon) ** 2);
      return d < nd ? gnb : nearest;
    });
  }, [placedPlans]);

  const handleMapClick = async (latitude: number, longitude: number) => {
    if (mapMode === "place_ue") {
      const nearest = findNearestGnodeb(latitude, longitude);
      const newUE: UEData = {
        id: crypto.randomUUID(),
        latitude,
        longitude,
        connected_gnodeb_id: nearest?.id ?? null,
        rsrp: -85,
        rsrq: -9,
        sinr: 12,
        throughput_mbps: 30,
      };
      setUeList(prev => [...prev, newUE]);
      setUePositions(prev => [...prev, [latitude, longitude]]);
      return;
    }
    if (mapMode === "place_gnodeb" || mapMode === "idle") {
      setClickedPosition({ lat: latitude, lon: longitude });
      setPlaceModalOpen(true);
    }
  };

  const applyRfCoverageToMap = (
    response: Awaited<ReturnType<typeof runRfCoverage>>,
    metric: CoverageMetric,
  ) => {
    
    const features = response.heatmap_geojson.features;
    const maxRenderablePoints = 40000;
    const stride = Math.max(1, Math.ceil(features.length / maxRenderablePoints));

    const points: [number, number][] = [];
    const values: number[] = [];
    const serving_gnb_ids: string[] = [];

    for (let i = 0; i < features.length; i += stride) {
      const feature = features[i];
      points.push([
        feature.geometry.coordinates[1],
        feature.geometry.coordinates[0],
      ]);

      const value = (() => {
        if (metric === "RSRQ") return Number(feature.properties.rsrq_db);
        if (metric === "SINR") return Number(feature.properties.sinr_db);
        if (metric === "Throughput") {
          const sinrDb = Number(feature.properties.sinr_db);
          if (isNaN(sinrDb) || !isFinite(sinrDb)) return 0;
          const sinrLinear = Math.max(Math.pow(10, sinrDb / 10), 1e-6);
          const throughput = (100e6 * Math.log2(1 + sinrLinear)) / 1e6;
          return isNaN(throughput) || !isFinite(throughput) ? 0 : throughput;
        }
        return Number(feature.properties.rsrp_dbm);
      })();

      values.push(value);
      serving_gnb_ids.push(String(feature.properties.serving_gnb_id));
    }

    setHeatmapData({ points, values, serving_gnb_ids });
  };

  const sampleCoverageHoles = (
    holes: Awaited<ReturnType<typeof runRfCoverage>>["coverage_holes_geojson"]["features"],
  ) => {
    const maxRenderableHoles = 8000;
    const stride = Math.max(1, Math.ceil(holes.length / maxRenderableHoles));
    const sampled: [number, number][] = [];
    for (let i = 0; i < holes.length; i += stride) {
      const feature = holes[i];
      sampled.push([
        feature.geometry.coordinates[1],
        feature.geometry.coordinates[0],
      ]);
    }
    return sampled;
  };

  const clearCoverageState = () => {
    setHeatmapData(null);
    setCoverageHoles([]);
    setCoverageStats(null);
    setInterferenceMatrix(null);
    setHeatmapVisible(false);
  };

  const refreshCoverageForPlanIds = async (gnbIds: string[]) => {
    if (gnbIds.length === 0) {
      clearCoverageState();
      return;
    }

    const sim = await runRfCoverage({
      project_id: projectId,
      gnb_ids: gnbIds,
      use_hybrid: false,
      environment,
      cell_type: cellType,
      threshold_dbm: thresholdDbm,
      resolution_m: Math.max(10, Math.min(200, gridResolutionM)),
      async_mode: false,
    });
    applyRfCoverageToMap(sim, heatmapMetric);
    setCoverageHoles(sampleCoverageHoles(sim.coverage_holes_geojson.features));
    setCoverageStats(sim.coverage_stats as CoverageStats);
    setInterferenceMatrix(sim.interference_matrix);
    setHeatmapVisible(true);
  };

  const handleConfirmPlacement = async () => {
    if (!clickedPosition) return;
    setPlacementLoading(true);
    setMapError(null);
    try {
      const created = await createGnb({
        project_id: projectId,
        lat: clickedPosition.lat,
        lon: clickedPosition.lon,
        height: placementForm.height,
        frequency_band: placementForm.frequency_band,
        tx_power_dbm: placementForm.tx_power_dbm,
        antenna_gain_dbi: placementForm.antenna_gain_dbi,
        azimuth: placementForm.azimuth,
        tilt: placementForm.tilt,
        environment,
        cell_type: cellType,
      });
      setSelectedGNodeB(created.id);
      addPlacedPlan({
        id: created.id,
        project_id: created.project_id,
        height_m: created.height,
        azimuth: placementForm.azimuth,
        tilt: placementForm.tilt,
        tx_power_dbm: created.tx_power_dbm,
        antenna_gain_dbi: created.antenna_gain_dbi,
        frequency_band: created.frequency_band,
        status: "draft",
        created_at: new Date().toISOString(),
        latitude: clickedPosition.lat,
        longitude: clickedPosition.lon,
      });
      
      // Set pending zoom to newly placed gNB - will execute when viewer is ready
      setPendingZoomToGnb({ id: created.id, lat: clickedPosition.lat, lon: clickedPosition.lon });
      
      await listQuery.refetch();

      try {
        // Send ALL placed gNodeB IDs (including the one just created) for combined coverage
        const allGnbIds = [...placedPlans.map((p) => p.id), created.id];
        const sim = await runRfCoverage({
          project_id: projectId,
          gnb_ids: allGnbIds,
          use_hybrid: false,
          environment,
          cell_type: cellType,
          threshold_dbm: thresholdDbm,
          resolution_m: Math.max(10, Math.min(200, gridResolutionM)),
          async_mode: false,
        });
        applyRfCoverageToMap(sim, heatmapMetric);
        setCoverageHoles(sampleCoverageHoles(sim.coverage_holes_geojson.features));
        setCoverageStats(sim.coverage_stats as CoverageStats);
        // Add to simulation history
        setSimulationHistory(prev => [
          ...prev.slice(-9), // Keep last 10 simulations
          {
            created_at: new Date().toISOString(),
            mean_rsrp: sim.coverage_stats?.mean_rsrp,
            pct_above_minus80dbm: sim.coverage_stats?.pct_above_minus80dbm,
            mean_throughput_mbps: sim.coverage_stats?.throughput_estimate_mbps,
          }
        ]);
        setInterferenceMatrix(sim.interference_matrix);
        setHeatmapVisible(true);
      } catch {
        setMapError("gNB placed, but RF simulation failed. Marker kept on map.");
      }
    } catch {
      setMapError("Unable to create gNodeB. Please try again.");
    } finally {
      setPlacementLoading(false);
      setPlaceModalOpen(false);
    }
  };

  const handleDeletePlan = async (planId: string) => {
    try {
      await deleteMutation.mutateAsync(planId);
      removePlacedPlan(planId);
      const rest = placedPlans.filter((item) => item.id !== planId);
      if (selectedGNodeB === planId) {
        setSelectedGNodeB(rest[0]?.id ?? null);
      }
      await refreshCoverageForPlanIds(rest.map((item) => item.id));
    } catch {
      setMapError("Network error: cannot delete gNodeB now.");
    }
  };

  const handleSelectPlan = async (planId: string) => {
    setSelectedGNodeB(planId);
    setMapError(null);
    try {
      await refreshCoverageForPlanIds(placedPlans.map((p) => p.id));
    } catch {
      setMapError("Unable to load selected gNodeB coverage.");
    }
  };

  const fetchHeatmapMetric = async (metric: CoverageMetric) => {
    // Normalize metric name to what backend expects (lowercase)
    const metricMap: Record<string, CoverageMetric> = {
      RSRP: "RSRP", RSRQ: "RSRQ", SINR: "SINR", Throughput: "RSRP",
    };
    const safeMetric = metricMap[metric] ?? "RSRP";
    const response = await getCoverageHeatmap(projectId, safeMetric);
    setHeatmapData({ points: response.points, values: response.values });
  };

  const handleComputeCoverage = async () => {
    try {
      setMapError(null);
      setCoveragePending(true);
      setCoverageStatusText("PENDING");
      setCoverageProgressPct(5);
      const planIds = placedPlans.map((item) => item.id);
      const queued = await triggerCoverageCompute(projectId, planIds, gridResolutionM);
      setCoverageTaskId(queued.task_id);
    } catch {
      setCoveragePending(false);
      setCoverageStatusText("FAILURE");
      setMapError("Coverage task failed to start.");
    }
  };

  const handleMetricChange = async (metric: CoverageMetric) => {
    try {
      setMapError(null);
      setHeatmapMetric(metric);
      if (totalSteps > 0) {
        const response = await getDigitalTwinHeatmap(projectId, currentStep, "Scenario A: baseline");
        const rawValues =
          metric === "RSRP"
            ? response.heatmap.rsrp
            : metric === "RSRQ"
            ? response.heatmap.rsrq
            : response.heatmap.sinr;
        const values = metric === "Throughput"
          ? (rawValues as number[]).map((sinr: number) => {
              if (isNaN(sinr) || !isFinite(sinr)) return 0;
              const sinrLinear = Math.max(Math.pow(10, sinr / 10), 1e-6);
              const throughput = (100e6 * Math.log2(1 + sinrLinear)) / 1e6;
              return isNaN(throughput) || !isFinite(throughput) ? 0 : throughput;
            })
          : rawValues;
        setHeatmapData({ points: response.heatmap.points, values });
        setUePositions(response.ues.positions ?? []);
      } else {
        await fetchHeatmapMetric(metric);
      }
    } catch {
      setMapError(`No ${metric} heatmap available yet. Run Compute Coverage first.`);
    }
  };

  useEffect(() => {
    if (!coverageTaskId) return;
    let pollCount = 0;
    const timer = setInterval(async () => {
      try {
        const status = await getCoverageTaskStatus(coverageTaskId);
        pollCount += 1;
        setCoverageStatusText(status.status);
        if (status.status === "PENDING") setCoverageProgressPct(20);
        if (status.status === "STARTED") setCoverageProgressPct(55);
        if (status.status === "RETRY") setCoverageProgressPct(65);
        if (status.status === "SUCCESS") {
          setCoveragePending(false);
          setCoverageProgressPct(100);
          setCoverageStats(status.result);
          // Add to simulation history
          setSimulationHistory(prev => [
            ...prev.slice(-9), // Keep last 10 simulations
            {
              created_at: new Date().toISOString(),
              mean_rsrp: status.result?.mean_rsrp,
              pct_above_minus80dbm: status.result?.pct_above_minus80dbm,
              mean_throughput_mbps: status.result?.throughput_estimate_mbps,
            }
          ]);
          await fetchHeatmapMetric(heatmapMetric);
          clearInterval(timer);
          return;
        }
        if (status.status === "FAILURE") {
          setCoveragePending(false);
          setCoverageProgressPct(100);
          setMapError("Coverage computation failed.");
          clearInterval(timer);
          return;
        }
        if (pollCount >= 180) {
          setCoveragePending(false);
          setCoverageStatusText("TIMEOUT");
          setMapError("Coverage computation timed out. Increase grid size (m) and retry.");
          clearInterval(timer);
        }
      } catch {
        setCoveragePending(false);
        setCoverageProgressPct(100);
        setCoverageStatusText("FAILURE");
        setMapError("Coverage status check failed.");
        clearInterval(timer);
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [coverageTaskId, heatmapMetric]);

  const fetchStep = async (step: number, metric: CoverageMetric) => {
    const response = await getDigitalTwinHeatmap(projectId, step, "Scenario A: baseline");
    const rawValues =
      metric === "RSRP"
        ? response.heatmap.rsrp
        : metric === "RSRQ"
        ? response.heatmap.rsrq
        : response.heatmap.sinr;
    const values = metric === "Throughput"
      ? (rawValues as number[]).map((sinr: number) => {
          if (isNaN(sinr) || !isFinite(sinr)) return 0;
          const sinrLinear = Math.max(Math.pow(10, sinr / 10), 1e-6);
          const throughput = (100e6 * Math.log2(1 + sinrLinear)) / 1e6;
          return isNaN(throughput) || !isFinite(throughput) ? 0 : throughput;
        })
      : rawValues;
    setHeatmapData({ points: response.heatmap.points, values });
    setUePositions(response.ues.positions ?? []);
  };

  const handleRunDynamicSimulation = async () => {
    try {
      setMapError(null);
      setDynamicPending(true);
      await runDigitalTwinSimulation(projectId, "Scenario A: baseline", 24, ueCount, "random_waypoint");
      const series = await getDigitalTwinSeries(projectId, "Scenario A: baseline");
      setKpiSeries(series.kpi_series);
      setTotalSteps(series.kpi_series.length);
      setCurrentStep(0);
      await fetchStep(0, heatmapMetric);
    } catch {
      setMapError("Dynamic simulation failed. Please retry.");
    } finally {
      setDynamicPending(false);
    }
  };

  const handleOptimizePlacement = async () => {
    try {
      setMapError(null);
      setOptimizePending(true);
      
      const response = await optimizePlacement({
        project_id: projectId,
        coverage_target_pct: 95,
        max_gnb_count: Math.max(placedPlans.length + 3, 4),
        threshold_dbm: thresholdDbm,
        resolution_m: 90,
      });
      
      if (response.suggestions.length === 0) {
        toast({
          title: "Optimization Complete",
          description: "No additional sites needed. Current coverage is optimal.",
          variant: "default"
        });
      } else {
        // Enable hexagonal mode for better coverage visualization
        setHeatmapMode("hex");
        
        setSuggestedSites(
          response.suggestions.map((item) => ({
            lat: item.suggested_lat,
            lon: item.suggested_lon,
            gainPct: item.expected_coverage_gain_pct,
            txPowerDbm: item.suggested_tx_power_dbm,
            antennaGainDbi: item.suggested_antenna_gain_dbi,
            heightM: item.suggested_height_m,
          }))
        );
        
        toast({
          title: "Optimization Complete",
          description: `Found ${response.suggestions.length} optimal site(s) using hexagonal grid model. Hexagonal mode enabled for better visualization.`,
          variant: "default"
        });
        
        // Automatically add suggested gNodeBs to placed plans
        response.suggestions.forEach((suggestion, index) => {
          const newGNodeB = {
            id: `suggested-${Date.now()}-${index}`,
            project_id: projectId,
            latitude: suggestion.suggested_lat,
            longitude: suggestion.suggested_lon,
            tx_power_dbm: suggestion.suggested_tx_power_dbm || 46,
            antenna_gain_dbi: suggestion.suggested_antenna_gain_dbi || 15,
            height_m: suggestion.suggested_height_m || 25,
            azimuth: 0,
            tilt: -4,
            status: "suggested",
            created_at: new Date().toISOString(),
          };
          addPlacedPlan(newGNodeB);
        });
      }
    } catch (error: any) {
      const errorMessage = error?.response?.data?.detail || error?.message || "Unable to generate placement optimization suggestions.";
      
      toast({
        title: "Optimization Failed",
        description: errorMessage,
        variant: "destructive"
      });
      
      setMapError(errorMessage);
    } finally {
      setOptimizePending(false);
    }
  };

  useEffect(() => {
    const microAllowed = environment === "urban" || environment === "dense_urban";
    if (!microAllowed && cellType === "micro") {
      setCellType("macro");
    }
  }, [environment, cellType]);

  useEffect(() => {
    setSimulationEnvironment({
      environment,
      cell_type: cellType,
      scenario_id: `${projectId}:default`,
    }).catch(() => undefined);
  }, [environment, cellType, projectId]);

  // Handle pending zoom operations when viewer becomes available
  useEffect(() => {
    if (pendingZoomToGnb && cesiumViewer && !cesiumViewer.isDestroyed() && cesiumViewer.scene && cesiumViewer.scene.camera) {
      const targetPosition = Cartesian3.fromDegrees(pendingZoomToGnb.lon, pendingZoomToGnb.lat, 5000);
      
      cesiumViewer.camera.flyTo({
        destination: targetPosition,
        duration: 1.5,
        complete: () => {
          setPendingZoomToGnb(null);
        },
        cancel: () => {
          setPendingZoomToGnb(null);
        }
      });
    }
  }, [cesiumViewer, pendingZoomToGnb]);

  const reportRows = useMemo(
    () =>
      placedPlans.map((plan, idx) => ({
        surface_km2: ((projectQuery.data?.bbox_lat_max ?? 0) - (projectQuery.data?.bbox_lat_min ?? 0)) *
          ((projectQuery.data?.bbox_lon_max ?? 0) - (projectQuery.data?.bbox_lon_min ?? 0)) *
          111.0 *
          111.0,
        covered_area_pct: coverageStats?.pct_above_minus80dbm ?? 0,
        focus_zone_pct: coverageStats?.rsrp_above_minus85_pct ?? 0,
        computation_zone_pct: coverageStats?.rsrp_above_minus100_pct ?? 0,
        site: `SITE-${idx + 1}`,
        transmitter: plan.id,
        active_status: plan.id === selectedGNodeB ? "active" : "standby",
        dx: 0,
        dy: 0,
        polarisation: "dual",
        antenna: plan.frequency_band ?? "n78",
        height_m: plan.height_m,
        azimuth_deg: plan.azimuth,
        mechanical_downtilt_deg: plan.tilt,
      })),
    [placedPlans, projectQuery.data, coverageStats, selectedGNodeB],
  );

  const handleExportCsv = () => {
    const activeColumns = Object.keys(reportColumns).filter((key) => reportColumns[key]);
    const rows = [activeColumns.join(",")];
    reportRows.forEach((row) => {
      rows.push(activeColumns.map((col) => String((row as Record<string, unknown>)[col] ?? "")).join(","));
    });
    const blob = new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `scenario-${projectId}-report.csv`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const handleExportPdf = () => {
    try {
      const selectedColumns = Object.keys(reportColumns).filter((k) => reportColumns[k]);
      generatePDFReport({
        rows: reportRows,
        projectName: projectQuery.data?.city_name ?? projectId,
        userName: user?.email ?? "-",
        environment,
        cellType,
        coveragePercent: coverageStats?.pct_above_minus80dbm ?? 0,
        selectedColumns,
      });
    } catch (err) {
      console.error("PDF generation error:", err);
      setMapError("Failed to generate PDF report.");
    }
  };

  useEffect(() => {
    if (!isPlaying || totalSteps <= 1) return;
    const timer = setInterval(async () => {
      setCurrentStep((prev) => {
        const next = prev + 1 >= totalSteps ? 0 : prev + 1;
        return next;
      });
    }, 900);
    return () => clearInterval(timer);
  }, [isPlaying, totalSteps]);

  useEffect(() => {
    if (totalSteps <= 0) return;
    fetchStep(currentStep, heatmapMetric);
  }, [currentStep, heatmapMetric, totalSteps]);

  return (
    <div className="flex h-full overflow-hidden">
      {!sidebarCollapsed && (
        <div className="relative shrink-0" style={{ width: Math.min(520, Math.max(220, sidebarWidth)) }}>
          <Sidebar
        project={projectQuery.data ?? null}
        plans={placedPlans}
        onDeletePlan={handleDeletePlan}
        onComputeCoverage={handleComputeCoverage}
        coveragePending={coveragePending}
        coverageStatusText={coverageStatusText}
        coverageStats={coverageStats}
        heatmapMetric={heatmapMetric}
        onMetricChange={handleMetricChange}
        heatmapVisible={heatmapVisible}
        onToggleHeatmap={() => setHeatmapVisible((prev) => !prev)}
        heatmapOpacity={heatmapOpacity}
        onHeatmapOpacityChange={setHeatmapOpacity}
        thresholdDbm={thresholdDbm}
        onThresholdDbmChange={setThresholdDbm}
        gridResolutionM={gridResolutionM}
        onGridResolutionChange={setGridResolutionM}
        onOptimizePlacement={handleOptimizePlacement}
        optimizePending={optimizePending}
        interferenceMatrix={interferenceMatrix}
        coverageProgressPct={coverageProgressPct}
        onRunDynamicSimulation={handleRunDynamicSimulation}
        dynamicPending={dynamicPending}
        currentStep={currentStep}
        totalSteps={totalSteps}
        onStepChange={setCurrentStep}
        onPlayToggle={() => setIsPlaying((prev) => !prev)}
        isPlaying={isPlaying}
        kpiSeries={kpiSeries}
        showUes={showUes}
        onToggleUes={() => setShowUes((prev) => !prev)}
        errorMessage={mapError}
            selectedPlanId={selectedGNodeB}
            onSelectPlan={handleSelectPlan}
            environment={environment}
            onEnvironmentChange={setEnvironment}
            cellType={cellType}
            onCellTypeChange={setCellType}
            heatmapMode={heatmapMode}
            onHeatmapModeChange={setHeatmapMode}
            cellRadiusM={cellRadiusM}
            onCellRadiusMChange={setCellRadiusM}
            ueCount={ueCount}
            onUeCountChange={(value) => setUeCount(Math.max(1, Math.min(500, value || 1)))}
            onOpenReport={() => setReportOpen(true)}
          />
          <div
            className="absolute right-0 top-0 h-full w-1 cursor-col-resize bg-border/60 hover:bg-emerald-500"
            onMouseDown={() => setIsResizing(true)}
          />
        </div>
      )}
      <button
        className="z-20 h-8 self-start rounded-r-md border border-l-0 border-border bg-card px-2 text-xs text-card-foreground"
        onClick={() => setSidebarCollapsed((prev) => !prev)}
      >
        {sidebarCollapsed ? "Show Panel" : "Hide Panel"}
      </button>
      <main className="h-full flex-1 overflow-hidden relative">
        {/* Map interaction toolbar */}
        <div className="absolute top-4 left-1/2 -translate-x-1/2 z-10 flex gap-2 bg-background/80 p-2 rounded border shadow">
          <Button
            variant={mapMode === "place_gnodeb" ? "primary" : "secondary"}
            onClick={() => setMapMode((m) => (m === "place_gnodeb" ? "idle" : "place_gnodeb"))}
            size="sm"
          >
            🗼 Place gNB
          </Button>
          <Button
            variant={mapMode === "place_ue" ? "primary" : "secondary"}
            onClick={() => setMapMode((m) => (m === "place_ue" ? "idle" : "place_ue"))}
            size="sm"
          >
            👤 Place UE
          </Button>
        </div>

        {/* UE Info Panel */}
        {selectedUE && (
          <div className="absolute bottom-4 right-4 z-50 bg-gray-900 border border-green-500 rounded-lg p-4 w-64 shadow-xl">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-green-400 font-bold text-sm">UE Information</h3>
              <Button variant="secondary" size="sm" onClick={() => setSelectedUE(null)}>✕</Button>
            </div>
            <div className="space-y-1 text-xs text-gray-300">
              <div className="flex justify-between">
                <span>Position:</span>
                <span className="text-white">{selectedUE.latitude.toFixed(4)}, {selectedUE.longitude.toFixed(4)}</span>
              </div>
              <div className="flex justify-between">
                <span>Connected gNB:</span>
                <span className="text-blue-400">{selectedUE.connected_gnodeb_id?.slice(0,8) ?? "None"}</span>
              </div>
              <div className="flex justify-between">
                <span>RSRP:</span>
                <span className="text-yellow-400">{selectedUE.rsrp} dBm</span>
              </div>
              <div className="flex justify-between">
                <span>RSRQ:</span>
                <span className="text-yellow-400">{selectedUE.rsrq} dB</span>
              </div>
              <div className="flex justify-between">
                <span>SINR:</span>
                <span className="text-green-400">{selectedUE.sinr} dB</span>
              </div>
              <div className="flex justify-between">
                <span>Throughput:</span>
                <span className="text-green-400">
                  {selectedUE.throughput_mbps !== null && selectedUE.throughput_mbps !== undefined && !isNaN(selectedUE.throughput_mbps)
                    ? `${selectedUE.throughput_mbps.toFixed(1)} Mbps`
                    : "N/A"
                  }
                </span>
              </div>
            </div>
          </div>
        )}

        <CesiumErrorBoundary>
        <CesiumViewer
          onMapClick={handleMapClick}
          heatmapMetric={heatmapMetric}
          heatmapData={heatmapData}
          coverageHoles={coverageHoles}
          suggestedSites={suggestedSites}
          showHeatmap={heatmapVisible}
          heatmapOpacity={heatmapOpacity}
          uePositions={uePositions}
          ueList={ueList}
          onUEClick={(id) => setSelectedUE(ueList.find((u) => u.id === id) || null)}
          showUes={showUes}
          buildings={buildings}
          showBuildings={showBuildings}
          onToggleBuildings={() => setShowBuildings(!showBuildings)}
                    heatmapMode={heatmapMode}
          cellRadiusM={cellRadiusM}
          gnodebs={placedPlans}
          selectedGnodebId={selectedGNodeB}
          liveKpis={liveKpis}
        />
        </CesiumErrorBoundary>
      </main>
      <Modal
        open={placeModalOpen}
        title="Place gNodeB"
        onClose={() => {
          if (!placementLoading) {
            setPlaceModalOpen(false);
          }
        }}
      >
        <div className="grid grid-cols-2 gap-3">
          <Input label="Latitude" value={clickedPosition?.lat?.toFixed(6) ?? ""} readOnly />
          <Input label="Longitude" value={clickedPosition?.lon?.toFixed(6) ?? ""} readOnly />
          <Input
            label="Height (m)"
            type="number"
            value={placementForm.height}
            onChange={(event) => setPlacementForm((prev) => ({ ...prev, height: Number(event.target.value) }))}
          />
          <Input
            label="Frequency band"
            value={placementForm.frequency_band}
            className="bg-input-background text-foreground"
            onChange={(event) =>
              setPlacementForm((prev) => ({ ...prev, frequency_band: event.target.value.trim() || "n78" }))
            }
          />
          <Input
            label="TX Power (dBm)"
            type="number"
            value={placementForm.tx_power_dbm}
            onChange={(event) => setPlacementForm((prev) => ({ ...prev, tx_power_dbm: Number(event.target.value) }))}
          />
          <Input
            label="Antenna Gain (dBi)"
            type="number"
            value={placementForm.antenna_gain_dbi}
            onChange={(event) =>
              setPlacementForm((prev) => ({ ...prev, antenna_gain_dbi: Number(event.target.value) }))
            }
          />
          <Input
            label="Azimuth"
            type="number"
            value={placementForm.azimuth}
            onChange={(event) => setPlacementForm((prev) => ({ ...prev, azimuth: Number(event.target.value) }))}
          />
          <Input
            label="Tilt"
            type="number"
            value={placementForm.tilt}
            onChange={(event) => setPlacementForm((prev) => ({ ...prev, tilt: Number(event.target.value) }))}
          />
        </div>
        <div className="mt-4 flex items-center justify-end gap-2">
          <Button variant="secondary" onClick={() => setPlaceModalOpen(false)} disabled={placementLoading}>
            Cancel
          </Button>
          <Button onClick={handleConfirmPlacement} disabled={placementLoading}>
            {placementLoading ? "Saving + Simulating..." : "Confirm placement"}
          </Button>
        </div>
      </Modal>
      <KPIDashboard
        projectId={projectId}
        coverageStats={coverageStats}
        simulationHistory={simulationHistory}
        gnodebCount={placedPlans.length}
      />
      <Modal open={reportOpen} title="Scenario Report Preview" onClose={() => setReportOpen(false)}>
        <div className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Project: <span className="text-foreground">{projectQuery.data?.city_name ?? "-"}</span> | Date:{" "}
            <span className="text-foreground">{new Date().toLocaleDateString()}</span>
          </p>
          <div className="grid grid-cols-2 gap-2">
            {Object.keys(reportColumns).map((column) => (
              <label key={column} className="flex items-center gap-2 text-xs text-foreground">
                <input
                  type="checkbox"
                  checked={reportColumns[column]}
                  onChange={(event) => setReportColumns((prev) => ({ ...prev, [column]: event.target.checked }))}
                />
                {column}
              </label>
            ))}
          </div>
          <div className="max-h-52 overflow-auto rounded border border-border">
            <table className="w-full text-left text-xs">
              <thead className="bg-muted">
                <tr>
                  {Object.keys(reportColumns)
                    .filter((col) => reportColumns[col])
                    .map((col) => (
                      <th key={col} className="px-2 py-1">
                        {col}
                      </th>
                    ))}
                </tr>
              </thead>
              <tbody>
                {reportRows.map((row, idx) => (
                  <tr key={idx} className="border-t border-border">
                    {Object.keys(reportColumns)
                      .filter((col) => reportColumns[col])
                      .map((col) => (
                        <td key={col} className="px-2 py-1">
                          {String((row as Record<string, unknown>)[col] ?? "")}
                        </td>
                      ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-end gap-2">
            <Button variant="secondary" onClick={handleExportCsv}>
              Export CSV
            </Button>
            <Button onClick={handleExportPdf}>Export PDF</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
