import { create } from "zustand";
import type { Viewer as CesiumJsViewer } from "cesium";

import { GNodeBPlan, Project } from "../types";

type MapState = {
  activeProject: Project | null;
  placedGNodeBs: GNodeBPlan[];
  heatmapVisible: boolean;
  heatmapOpacity: number;
  selectedGNodeB: string | null;
  cesiumViewer: CesiumJsViewer | null;
  setActiveProject: (project: Project | null) => void;
  setPlacedGNodeBs: (plans: GNodeBPlan[]) => void;
  addPlacedGNodeB: (plan: GNodeBPlan) => void;
  removePlacedGNodeB: (planId: string) => void;
  setHeatmapVisible: (visible: boolean) => void;
  setHeatmapOpacity: (opacity: number) => void;
  setSelectedGNodeB: (planId: string | null) => void;
  setCesiumViewer: (viewer: CesiumJsViewer | null) => void;
};

export const useMapStore = create<MapState>((set) => ({
  activeProject: null,
  placedGNodeBs: [],
  heatmapVisible: false,
  heatmapOpacity: 0.85,
  selectedGNodeB: null,
  cesiumViewer: null,
  setActiveProject: (activeProject) => set({ activeProject }),
  setPlacedGNodeBs: (placedGNodeBs) => set({ placedGNodeBs }),
  addPlacedGNodeB: (plan) =>
    set((state) => ({ placedGNodeBs: [...state.placedGNodeBs, plan] })),
  removePlacedGNodeB: (planId) =>
    set((state) => ({
      placedGNodeBs: state.placedGNodeBs.filter((item) => item.id !== planId),
    })),
  setHeatmapVisible: (heatmapVisible) => set({ heatmapVisible }),
  setHeatmapOpacity: (heatmapOpacity) => set({ heatmapOpacity: Math.max(0.05, Math.min(1, heatmapOpacity)) }),
  setSelectedGNodeB: (selectedGNodeB) => set({ selectedGNodeB }),
  setCesiumViewer: (cesiumViewer) => set({ cesiumViewer }),
}));
