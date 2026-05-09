import { useEffect, useRef } from "react";
import { Cartesian3, Color, Entity, PointPrimitiveCollection } from "cesium";
import { useCesium } from "resium";
import { GNodeBPlan } from "../../types";
import { LiveKpi } from "../../api/kpi";

type Metric = "RSRP" | "RSRQ" | "SINR" | "Throughput";

type HeatmapLayerProps = {
  metric: Metric;
  data: { points: [number, number][]; values: number[]; serving_gnb_ids?: string[] } | null;
  visible: boolean;
  opacity: number;
  coverageHoles?: [number, number][];
  showBestServer?: boolean;
  mode?: "radial" | "hex";
  cellRadiusM?: number;
  gnodebs?: GNodeBPlan[];
  liveKpis?: Record<string, LiveKpi>;
};

const GNB_PALETTE = [
  "#e6194b","#3cb44b","#4363d8","#f58231","#911eb4",
  "#42d4f4","#f032e6","#bfef45","#fabed4","#469990",
];

function hexToColor(hex: string, alpha: number): Color {
  const r = parseInt(hex.slice(1, 3), 16) / 255;
  const g = parseInt(hex.slice(3, 5), 16) / 255;
  const b = parseInt(hex.slice(5, 7), 16) / 255;
  return new Color(r, g, b, alpha);
}

/**
 * Correct per-metric color scales (3GPP aligned)
 * RSRP:  > -70 excellent … < -110 very bad
 * RSRQ:  > -6  excellent … < -19  very bad  (3GPP TS 36.133 range: -3 to -19.5 dB)
 * SINR:  > 20  excellent … < -3   very bad
 * Throughput: Shannon-estimated Mbps
 */
function colorForValue(metric: Metric, value: number, opacity: number): Color {
  if (metric === "RSRP") {
    if (value > -70)  return new Color(0.00, 1.00, 0.00, opacity); // excellent – bright green
    if (value > -80)  return new Color(0.50, 1.00, 0.00, opacity); // good      – yellow-green
    if (value > -90)  return new Color(1.00, 1.00, 0.00, opacity); // fair      – yellow
    if (value > -100) return new Color(1.00, 0.60, 0.00, opacity); // poor      – orange
    if (value > -110) return new Color(1.00, 0.20, 0.00, opacity); // bad       – red-orange
    return new Color(0.60, 0.00, 0.00, opacity);                   // very bad  – dark red
  }

  if (metric === "RSRQ") {
    // 3GPP range approx –3 dB (best) to –19.5 dB (worst)
    if (value >= -6)  return hexToColor("#22c55e", opacity); // excellent
    if (value >= -10) return hexToColor("#86efac", opacity); // good
    if (value >= -14) return hexToColor("#eab308", opacity); // fair
    if (value >= -17) return hexToColor("#f97316", opacity); // poor
    return hexToColor("#ef4444", opacity);                   // bad
  }

  if (metric === "SINR") {
    // Typical 5G NR SINR thresholds
    if (value >= 20) return hexToColor("#22c55e", opacity); // excellent
    if (value >= 13) return hexToColor("#86efac", opacity); // good
    if (value >= 3)  return hexToColor("#eab308", opacity); // fair
    if (value >= -3) return hexToColor("#f97316", opacity); // poor
    return hexToColor("#ef4444", opacity);                  // bad
  }

  if (metric === "Throughput") {
    if (value >= 150) return hexToColor("#22c55e", opacity);
    if (value >= 75)  return hexToColor("#86efac", opacity);
    if (value >= 30)  return hexToColor("#eab308", opacity);
    if (value >= 5)   return hexToColor("#f97316", opacity);
    return hexToColor("#ef4444", opacity);
  }

  return new Color(0.5, 0.5, 0.5, opacity);
}

function buildHexagon(lat: number, lon: number, radiusM: number): number[] {
  const coords: number[] = [];
  const degLatPerM = 1 / 111320;
  const degLonPerM = 1 / (111320 * Math.cos((lat * Math.PI) / 180));
  for (let i = 0; i < 6; i++) {
    const a = (Math.PI / 3) * i;
    coords.push(lon + Math.cos(a) * radiusM * degLonPerM, lat + Math.sin(a) * radiusM * degLatPerM);
  }
  return coords;
}

// ── Legend data ──────────────────────────────────────────────────────────────
const LEGEND: Record<Metric, Array<{ color: string; label: string }>> = {
  RSRP: [
    { color: "#00ff00", label: "> −70 dBm  Excellent" },
    { color: "#80ff00", label: "−70 → −80  Good" },
    { color: "#ffff00", label: "−80 → −90  Fair" },
    { color: "#ff9900", label: "−90 → −100 Poor" },
    { color: "#ff3300", label: "−100 → −110 Bad" },
    { color: "#990000", label: "< −110 dBm  Very Bad" },
  ],
  RSRQ: [
    { color: "#22c55e", label: "> −6 dB   Excellent" },
    { color: "#86efac", label: "−6 → −10  Good" },
    { color: "#eab308", label: "−10 → −14 Fair" },
    { color: "#f97316", label: "−14 → −17 Poor" },
    { color: "#ef4444", label: "< −17 dB  Bad" },
  ],
  SINR: [
    { color: "#22c55e", label: "≥ 20 dB  Excellent" },
    { color: "#86efac", label: "13 → 20  Good" },
    { color: "#eab308", label: "3 → 13   Fair" },
    { color: "#f97316", label: "−3 → 3   Poor" },
    { color: "#ef4444", label: "< −3 dB  Bad" },
  ],
  Throughput: [
    { color: "#22c55e", label: "≥ 150 Mbps Excellent" },
    { color: "#86efac", label: "75–150     Good" },
    { color: "#eab308", label: "30–75      Fair" },
    { color: "#f97316", label: "5–30       Poor" },
    { color: "#ef4444", label: "< 5 Mbps   Bad" },
  ],
};

export function HeatmapLayer({
  metric,
  data,
  visible,
  opacity,
  coverageHoles = [],
  showBestServer = false,
  mode = "radial",
  cellRadiusM = 1200,
  gnodebs = [],
  liveKpis = {},
}: HeatmapLayerProps) {
  const { viewer } = useCesium();
  const collectionRef = useRef<PointPrimitiveCollection | null>(null);
  const entityRef = useRef<Entity[]>([]);

  useEffect(() => {
    if (!viewer || viewer.isDestroyed()) return;

    // Cleanup
    if (collectionRef.current) {
      try { viewer.scene.primitives.remove(collectionRef.current); } catch { /* ok */ }
      collectionRef.current = null;
    }
    entityRef.current.forEach((e) => { try { viewer.entities.remove(e); } catch { /* ok */ } });
    entityRef.current = [];

    if (!visible) return;

    const hasGridData = data && data.points.length > 0 && data.values.length > 0;

    // ── Hex/radial overlays per gNB ─────────────────────────────────────────
    if (gnodebs.length > 0) {
      const targets = gnodebs.filter((g) => g.latitude !== undefined && g.longitude !== undefined);
      for (const gnb of targets) {
        if (viewer.isDestroyed()) break;

        let metricValue: number;
        if (hasGridData) {
          const lat = gnb.latitude as number;
          const lon = gnb.longitude as number;
          const radiusDeg = cellRadiusM / 111320;
          let sum = 0, count = 0;
          for (let i = 0; i < data.points.length; i++) {
            if (Math.abs(data.points[i][0] - lat) <= radiusDeg &&
                Math.abs(data.points[i][1] - lon) <= radiusDeg * 1.5) {
              sum += data.values[i]; count++;
            }
          }
          metricValue = count > 0 ? sum / count : -95;
        } else {
          const kpi = liveKpis[gnb.id];
          metricValue =
            metric === "RSRP"       ? (kpi?.rsrp ?? -95)
            : metric === "RSRQ"    ? (kpi?.rsrq ?? -12)
            : metric === "SINR"    ? (kpi?.sinr ?? 5)
            : (kpi?.throughput_mbps ?? 10);
        }

        const color = colorForValue(metric, metricValue, opacity * 0.7);

        if (mode === "hex") {
          const hexCoords = buildHexagon(gnb.latitude as number, gnb.longitude as number, cellRadiusM);
          entityRef.current.push(viewer.entities.add(new Entity({
            polygon: {
              hierarchy: Cartesian3.fromDegreesArray(hexCoords),
              material: color.withAlpha(opacity * 0.45),
              outline: true,
              outlineColor: Color.WHITE.withAlpha(0.65),
              height: 4,
            },
          })));
        } else {
          [1, 0.72, 0.46, 0.22].forEach((ratio, idx) => {
            if (viewer.isDestroyed()) return;
            entityRef.current.push(viewer.entities.add(new Entity({
              position: Cartesian3.fromDegrees(gnb.longitude as number, gnb.latitude as number),
              ellipse: {
                semiMajorAxis: cellRadiusM * ratio,
                semiMinorAxis: cellRadiusM * ratio,
                material: new Color(color.red, color.green, color.blue, opacity * (0.16 + (3 - idx) * 0.09)),
                outline: idx === 0,
                outlineColor: Color.WHITE.withAlpha(0.35),
                height: 3 + idx,
              },
            })));
          });
        }
      }
    }

    // ── Point-cloud from RF grid data ────────────────────────────────────────
    if (hasGridData) {
      const collection = new PointPrimitiveCollection();
      const size   = Math.min(data.points.length, data.values.length);
      const stride = Math.max(1, Math.ceil(size / 40000));
      const gnbIdMap = new Map<string, number>();
      let nextIdx = 0;

      for (let i = 0; i < size; i += stride) {
        const [lat, lon] = data.points[i];
        let color: Color;
        if (showBestServer && data.serving_gnb_ids?.[i]) {
          const gid = data.serving_gnb_ids[i];
          if (!gnbIdMap.has(gid)) gnbIdMap.set(gid, nextIdx++);
          color = hexToColor(GNB_PALETTE[gnbIdMap.get(gid)! % GNB_PALETTE.length], opacity);
        } else {
          color = colorForValue(metric, data.values[i], opacity);
        }
        collection.add({ position: Cartesian3.fromDegrees(lon, lat, 40), color, pixelSize: 8, disableDepthTestDistance: Number.POSITIVE_INFINITY });
      }

      for (const [lat, lon] of coverageHoles) {
        collection.add({ position: Cartesian3.fromDegrees(lon, lat, 42), color: new Color(1, 0, 0, Math.min(1, opacity + 0.1)), pixelSize: 10, disableDepthTestDistance: Number.POSITIVE_INFINITY });
      }

      if (!viewer.isDestroyed()) {
        viewer.scene.primitives.add(collection);
        collectionRef.current = collection;
      }
    }

    return () => {
      if (!viewer || viewer.isDestroyed()) return;
      if (collectionRef.current) { try { viewer.scene.primitives.remove(collectionRef.current); } catch { /* ok */ } collectionRef.current = null; }
      entityRef.current.forEach((e) => { try { viewer.entities.remove(e); } catch { /* ok */ } });
      entityRef.current = [];
    };
  }, [viewer, metric, data, visible, opacity, coverageHoles, showBestServer, mode, gnodebs, liveKpis, cellRadiusM]);

  if (!visible) return null;

  const items = LEGEND[metric];

  return (
    // ── Legend pinned top-RIGHT ───────────────────────────────────────────────
    <div className="pointer-events-none absolute top-16 right-4 z-50 rounded-xl border border-white/20 bg-black/75 px-3 py-2 shadow-xl backdrop-blur-sm">
      <p className="mb-1.5 text-[11px] font-bold uppercase tracking-widest text-white/80">{metric}</p>
      <div className="space-y-1">
        {items.map((item) => (
          <div key={item.label} className="flex items-center gap-2">
            <span className="inline-block h-3 w-5 flex-shrink-0 rounded-sm" style={{ background: item.color }} />
            <span className="font-mono text-[10px] text-white/90">{item.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
