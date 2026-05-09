import { useEffect, useRef, useState } from "react";
import {
  Cartesian2,
  Cartesian3,
  Cartographic,
  ClassificationType,
  Color,
  Entity,
  EntityCollection,
  Ion,
  Math as CesiumMath,
  ScreenSpaceEventType,
  TerrainProvider,
  Viewer as CesiumJsViewer,
  createOsmBuildingsAsync,
  createWorldTerrainAsync,
} from "cesium";
import {
  CesiumComponentRef,
  ScreenSpaceEvent,
  ScreenSpaceEventHandler,
  Viewer,
} from "resium";

import { CitySearchControl } from "./CitySearchControl";
import { GNodeBLayer } from "./GNodeBLayer";
import { HeatmapLayer } from "./HeatmapLayer";
import { SuggestedSiteLayer } from "./SuggestedSiteLayer";
import { UELayer } from "./UELayer";
import { InterferenceLayer } from "./InterferenceLayer";
import { LiveKpi } from "../../api/kpi";
import { GNodeBPlan } from "../../types";
import { useMapStore } from "../../store/mapStore";

type BuildingFeature = {
  id: string;
  footprint: number[][];  // [[lon,lat], [lon,lat], ...]
  height_m: number;
  osm_id?: number;
  building_type?: string;
};

const cesiumToken = import.meta.env.VITE_CESIUM_ION_TOKEN;
if (cesiumToken) {
  Ion.defaultAccessToken = cesiumToken;
}

type CesiumViewerProps = {
  onMapClick: (latitude: number, longitude: number) => void;
  heatmapMetric: "RSRP" | "RSRQ" | "SINR" | "Throughput";
  heatmapData: { points: [number, number][]; values: number[]; serving_gnb_ids?: string[] } | null;
  coverageHoles?: [number, number][];
  suggestedSites?: Array<{ lat: number; lon: number; gainPct: number }>;
  showHeatmap: boolean;
  heatmapOpacity?: number;
  uePositions?: [number, number][];
  ueList?: { id: string; latitude: number; longitude: number }[];
  showUes?: boolean;
  onUEClick?: (id: string) => void;
  buildings?: BuildingFeature[];
  showBuildings?: boolean;
  onToggleBuildings?: () => void;
    heatmapMode?: "radial" | "hex";
  cellRadiusM?: number;
  gnodebs?: GNodeBPlan[];
  selectedGnodebId?: string | null;
  liveKpis?: Record<string, LiveKpi>;
};

export function CesiumViewer({
  onMapClick,
  heatmapMetric,
  heatmapData,
  coverageHoles = [],
  suggestedSites = [],
  showHeatmap = false,
  heatmapOpacity = 0.5,
  uePositions = [],
  ueList = [],
  showUes = true,
  onUEClick,
  buildings = [],
  showBuildings = true,
  onToggleBuildings,
    heatmapMode = "radial",
  cellRadiusM = 1200,
  gnodebs = [],
  selectedGnodebId = null,
  liveKpis = {},
}: CesiumViewerProps) {
  const viewerRef = useRef<CesiumComponentRef<CesiumJsViewer> | null>(null);
  // Start at a neutral world-level view — not Paris
  const flyTarget = useRef(Cartesian3.fromDegrees(0, 20, 15_000_000));
  const [terrainProvider, setTerrainProvider] = useState<TerrainProvider | undefined>(undefined);
  const [viewerReady, setViewerReady] = useState(false);
  const buildingsCollectionRef = useRef<EntityCollection | null>(null);
  const setCesiumViewer = useMapStore((state) => state.setCesiumViewer);

  // Check viewer readiness and set viewer in store
  useEffect(() => {
    const checkViewerReady = () => {
      const viewer = viewerRef.current?.cesiumElement;
      if (viewer && !viewer.isDestroyed() && viewer.scene && viewer.scene.globe && viewer.camera) {
        setViewerReady(true);
        setCesiumViewer(viewer);
        return true;
      }
      return false;
    };

    // Initial check
    if (!checkViewerReady()) {
      // Poll for viewer readiness if not ready initially
      const interval = setInterval(() => {
        if (checkViewerReady()) {
          clearInterval(interval);
        }
      }, 100);

      // Cleanup interval after 5 seconds max
      const timeout = setTimeout(() => {
        clearInterval(interval);
      }, 5000);

      return () => {
        clearInterval(interval);
        clearTimeout(timeout);
      };
    }
  }, [setCesiumViewer]);

  // Cleanup viewer on unmount
  useEffect(() => {
    return () => {
      setCesiumViewer(null);
    };
  }, [setCesiumViewer]);

  // On mount: fly to user's real geolocation
  useEffect(() => {
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;
    if (typeof navigator !== "undefined" && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          if (!viewer || viewer.isDestroyed()) return;
          const dest = Cartesian3.fromDegrees(pos.coords.longitude, pos.coords.latitude, 50_000);
          flyTarget.current = dest;
          viewer.camera.flyTo({ destination: dest, duration: 1.5 });
        },
        () => {
          // Geolocation denied — stay at world view
        },
      );
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    let isMounted = true;
    createWorldTerrainAsync().then((provider) => {
      if (isMounted) setTerrainProvider(provider);
    });
    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    let isMounted = true;
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;
    createOsmBuildingsAsync().then((tileset) => {
      if (!isMounted) return;
      if (viewer.isDestroyed()) return;
      viewer.scene.primitives.add(tileset);
    });
    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;

    // Create buildings collection if it doesn't exist
    if (!buildingsCollectionRef.current) {
      buildingsCollectionRef.current = new EntityCollection();
      viewer.entities.add(buildingsCollectionRef.current);
    }

    const collection = buildingsCollectionRef.current;
    collection.removeAll();

    if (showBuildings && buildings.length > 0) {
      buildings.forEach((building) => {
        if (building.footprint.length < 3) return;

        // Flatten footprint coordinates for Cesium
        const flatCoords = building.footprint.flat();
        
        const entity = new Entity({
          id: building.id,
          polygon: {
            hierarchy: Cartesian3.fromDegreesArray(flatCoords),
            extrudedHeight: building.height_m,
            material: Color.WHITE.withAlpha(0.25),
            outline: false,
            classificationType: ClassificationType.TERRAIN,
          },
        });
        collection.add(entity);
      });
    }

    return () => {
      if (buildingsCollectionRef.current) {
        buildingsCollectionRef.current.removeAll();
      }
    };
  }, [buildings, showBuildings]);

  const handleCitySearch = (latitude: number, longitude: number, _cityName: string) => {
    flyTarget.current = Cartesian3.fromDegrees(longitude, latitude, 9000);
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;
    viewer.camera.flyTo({
      destination: flyTarget.current,
      duration: 1.2,
    });
  };

  const handleMapClick = (event: { position: Cartesian2 } | { startPosition: Cartesian2; endPosition: Cartesian2 }) => {
    if (!("position" in event)) return;
    const viewer = viewerRef.current?.cesiumElement;
    if (!viewer || viewer.isDestroyed()) return;

    // Check picking first
    const picked = viewer.scene.pick(event.position);
    if (picked?.id?.name?.startsWith("ue-")) {
      const ueId = picked.id.name.replace("ue-", "");
      onUEClick?.(ueId);
      return;
    }

    const pickedCartesian = viewer.camera.pickEllipsoid(event.position, viewer.scene.globe.ellipsoid);
    if (!pickedCartesian) return;

    const cartographic = Cartographic.fromCartesian(pickedCartesian);
    const latitude = CesiumMath.toDegrees(cartographic.latitude);
    const longitude = CesiumMath.toDegrees(cartographic.longitude);
    onMapClick(latitude, longitude);
  };

  return (
    <div className="relative h-full w-full" style={{ width: '100%', height: '100vh' }}>
      <CitySearchControl onResult={handleCitySearch} />
      <div className="absolute top-4 right-4 z-10 flex flex-col gap-2">
        {onToggleBuildings && (
          <button
            onClick={onToggleBuildings}
            className="rounded-md border border-border bg-card/90 px-3 py-2 text-sm font-medium text-card-foreground shadow-md transition-colors hover:bg-card"
          >
            {showBuildings ? "Hide Custom Buildings" : "Show Custom Buildings"}
          </button>
        )}
              </div>
      <Viewer
        ref={viewerRef}
        full
        terrainProvider={terrainProvider}
        animation={false}
        timeline={false}
        selectionIndicator
        baseLayerPicker={false}
        style={{ width: '100%', height: '100%' }}
      >
        <GNodeBLayer plans={viewerReady ? gnodebs : []} selectedId={selectedGnodebId} liveKpis={liveKpis} hexMode={heatmapMode === "hex"} cellRadiusM={cellRadiusM} />
        <HeatmapLayer
          metric={heatmapMetric}
          data={viewerReady ? heatmapData : null}
          coverageHoles={coverageHoles}
          visible={showHeatmap && viewerReady}
          opacity={heatmapOpacity}
                    mode={heatmapMode}
          cellRadiusM={cellRadiusM}
          gnodebs={gnodebs}
          liveKpis={liveKpis}
        />
        <SuggestedSiteLayer points={viewerReady ? suggestedSites : []} />
        <UELayer ues={viewerReady && ueList.length > 0 ? ueList : uePositions.map((p, i) => ({ id: `legacy-${i}`, latitude: p[0], longitude: p[1] }))} visible={showUes && viewerReady} />
        <InterferenceLayer gnodebs={viewerReady ? gnodebs.map(gnb => ({
          id: gnb.id,
          latitude: gnb.latitude || 0,
          longitude: gnb.longitude || 0,
          txPowerDbm: gnb.tx_power_dbm || 30,
          antennaGainDbi: gnb.antenna_gain_dbi || 15
        })) : []} />
        <ScreenSpaceEventHandler>
          <ScreenSpaceEvent action={handleMapClick} type={ScreenSpaceEventType.LEFT_CLICK} />
        </ScreenSpaceEventHandler>
      </Viewer>
    </div>
  );
}
