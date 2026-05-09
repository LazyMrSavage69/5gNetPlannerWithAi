import { memo } from "react";
import { GNodeBMarker } from "./GNodeBMarker";
import { LiveKpi } from "../../api/kpi";
import { GNodeBPlan } from "../../types";

type GNodeBLayerProps = {
  plans?: GNodeBPlan[];
  selectedId?: string | null;
  liveKpis?: Record<string, LiveKpi>;
  hexMode?: boolean;
  cellRadiusM?: number;
};

const GNodeBLayer = memo(function GNodeBLayer({ plans = [], selectedId = null, liveKpis = {}, hexMode = false, cellRadiusM = 0 }: GNodeBLayerProps) {
  return (
    <>
      {plans
        .filter((plan) => plan.latitude !== undefined && plan.longitude !== undefined)
        .map((plan) => {
          const kpi = liveKpis[plan.id];
          const kpiLabel = kpi
            ? `gNB\nRSRP ${kpi.rsrp.toFixed(1)} dBm\nRSRQ ${kpi.rsrq.toFixed(1)} dB\nSINR ${kpi.sinr.toFixed(1)} dB\nThr ${(kpi.throughput_mbps !== null && kpi.throughput_mbps !== undefined && !isNaN(kpi.throughput_mbps) ? kpi.throughput_mbps.toFixed(1) : 'N/A')} Mbps\nHO ${kpi.handover_count}\nUE ${kpi.connected_ues}`
            : "gNB";
          return (
          <GNodeBMarker
            key={plan.id}
            id={plan.id}
            latitude={plan.latitude as number}
            longitude={plan.longitude as number}
            selected={selectedId === plan.id}
            azimuth={plan.azimuth}
            kpiLabel={kpiLabel}
            txPowerDbm={plan.tx_power_dbm}
            antennaGainDbi={plan.antenna_gain_dbi}
            hexMode={hexMode}
            cellRadiusM={cellRadiusM}
          />
          );
        })}
    </>
  );
}, (prevProps, nextProps) => {
  // Custom comparison function for better memoization
  const prevPlans = prevProps.plans || [];
  const nextPlans = nextProps.plans || [];
  const prevLiveKpis = prevProps.liveKpis || {};
  const nextLiveKpis = nextProps.liveKpis || {};
  
  const plansEqual = 
    prevPlans.length === nextPlans.length &&
    prevPlans.every((plan, index) => {
      const nextPlan = nextPlans[index];
      return plan.id === nextPlan.id &&
             plan.latitude === nextPlan.latitude &&
             plan.longitude === nextPlan.longitude &&
             plan.azimuth === nextPlan.azimuth;
    });
  
  const selectedIdEqual = prevProps.selectedId === nextProps.selectedId;
  
  const liveKpisEqual = 
    Object.keys(prevLiveKpis).length === Object.keys(nextLiveKpis).length &&
    Object.keys(prevLiveKpis).every(key => {
      const prevKpi = prevLiveKpis[key];
      const nextKpi = nextLiveKpis[key];
      if (!prevKpi && !nextKpi) return true;
      if (!prevKpi || !nextKpi) return false;
      return prevKpi.rsrp === nextKpi.rsrp &&
             prevKpi.rsrq === nextKpi.rsrq &&
             prevKpi.sinr === nextKpi.sinr &&
             prevKpi.throughput_mbps === nextKpi.throughput_mbps &&
             prevKpi.handover_count === nextKpi.handover_count &&
             prevKpi.connected_ues === nextKpi.connected_ues;
    });
  
  return plansEqual && selectedIdEqual && liveKpisEqual;
});

export { GNodeBLayer };
