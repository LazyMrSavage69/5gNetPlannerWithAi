import { useEffect, useRef } from "react";
import {
  Cartesian2,
  Cartesian3,
  Color,
  Entity,
  HeightReference,
  LabelStyle,
  VerticalOrigin,
} from "cesium";
import { useCesium } from "resium";

// ── Device type palette ─────────────────────────────────────────────────────
export type DeviceType = "smartphone" | "laptop" | "tablet" | "car" | "monitor" | "wifi";

const DEVICE_COLORS: Record<DeviceType, string> = {
  smartphone: "#6366f1", // indigo
  laptop:     "#0ea5e9", // sky
  tablet:     "#8b5cf6", // violet
  car:        "#f59e0b", // amber
  monitor:    "#10b981", // emerald
  wifi:       "#ec4899", // pink
};

/** Map a deterministic device type from the UE id string */
function deviceTypeFromId(id: string): DeviceType {
  const types: DeviceType[] = ["smartphone", "laptop", "tablet", "car", "monitor", "wifi"];
  let hash = 0;
  for (let i = 0; i < id.length; i++) hash = (hash * 31 + id.charCodeAt(i)) >>> 0;
  return types[hash % types.length];
}

/** Lucide-style SVG icons as inline SVG data-URIs, 32×32 */
function createDeviceIcon(type: DeviceType): string {
  const fill   = "none";
  const stroke = "#ffffff";
  const bg     = DEVICE_COLORS[type];
  const sw     = "1.8";

  const iconPaths: Record<DeviceType, string> = {
    smartphone: `
      <rect x="9" y="3" width="14" height="22" rx="2" stroke="${stroke}" stroke-width="${sw}" fill="${fill}"/>
      <line x1="16" y1="20" x2="16" y2="20" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round"/>`,

    laptop: `
      <rect x="4" y="9" width="24" height="15" rx="1.5" stroke="${stroke}" stroke-width="${sw}" fill="${fill}"/>
      <path d="M2 24h28l-2 3H4z" stroke="${stroke}" stroke-width="${sw}" fill="${fill}" stroke-linejoin="round"/>`,

    tablet: `
      <rect x="7" y="2" width="18" height="28" rx="2" stroke="${stroke}" stroke-width="${sw}" fill="${fill}"/>
      <line x1="16" y1="25" x2="16" y2="25" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round"/>`,

    car: `
      <path d="M6 21a3 3 0 1 0 6 0 3 3 0 0 0-6 0" stroke="${stroke}" stroke-width="${sw}" fill="${fill}"/>
      <path d="M20 21a3 3 0 1 0 6 0 3 3 0 0 0-6 0" stroke="${stroke}" stroke-width="${sw}" fill="${fill}"/>
      <path d="M6 21H3v-8l3-7h18l3 7v8h-3" stroke="${stroke}" stroke-width="${sw}" fill="${fill}" stroke-linejoin="round"/>
      <path d="M3 13h26" stroke="${stroke}" stroke-width="${sw}"/>`,

    monitor: `
      <rect x="2" y="4" width="28" height="18" rx="2" stroke="${stroke}" stroke-width="${sw}" fill="${fill}"/>
      <line x1="10" y1="28" x2="22" y2="28" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round"/>
      <line x1="16" y1="22" x2="16" y2="28" stroke="${stroke}" stroke-width="${sw}"/>`,

    wifi: `
      <path d="M5 15.5A16 16 0 0 1 27 15.5" stroke="${stroke}" stroke-width="${sw}" fill="${fill}" stroke-linecap="round"/>
      <path d="M9 19.5A10 10 0 0 1 23 19.5" stroke="${stroke}" stroke-width="${sw}" fill="${fill}" stroke-linecap="round"/>
      <path d="M13 23.5A4 4 0 0 1 19 23.5" stroke="${stroke}" stroke-width="${sw}" fill="${fill}" stroke-linecap="round"/>
      <circle cx="16" cy="27" r="1.5" fill="${stroke}"/>`,
  };

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="32" height="32">
    <circle cx="16" cy="16" r="15" fill="${bg}" opacity="0.92"/>
    <circle cx="16" cy="16" r="15" fill="none" stroke="white" stroke-width="1.2" opacity="0.5"/>
    ${iconPaths[type]}
  </svg>`;

  return `data:image/svg+xml;base64,${btoa(svg)}`;
}

// Pre-build icon cache
const ICON_CACHE: Record<DeviceType, string> = {
  smartphone: createDeviceIcon("smartphone"),
  laptop:     createDeviceIcon("laptop"),
  tablet:     createDeviceIcon("tablet"),
  car:        createDeviceIcon("car"),
  monitor:    createDeviceIcon("monitor"),
  wifi:       createDeviceIcon("wifi"),
};

const DEVICE_LABELS: Record<DeviceType, string> = {
  smartphone: "📱",
  laptop:     "💻",
  tablet:     "🖥",
  car:        "🚗",
  monitor:    "🖥",
  wifi:       "📡",
};

// ── Component ────────────────────────────────────────────────────────────────

type UEItem = { id: string; latitude: number; longitude: number };

type UELayerProps = {
  ues: UEItem[];
  visible: boolean;
};

export function UELayer({ ues, visible }: UELayerProps) {
  const { viewer } = useCesium();
  const entityRef = useRef<Entity[]>([]);

  useEffect(() => {
    if (!viewer || viewer.isDestroyed()) return;

    // Cleanup previous entities
    entityRef.current.forEach((entity) => {
      try { viewer.entities.remove(entity); } catch { /* destroyed */ }
    });
    entityRef.current = [];

    if (!visible || ues.length === 0) return;

    for (let i = 0; i < ues.length; i++) {
      if (viewer.isDestroyed()) break;
      const ue = ues[i];
      const deviceType = deviceTypeFromId(ue.id);
      const icon       = ICON_CACHE[deviceType];
      const label      = DEVICE_LABELS[deviceType];
      const color      = DEVICE_COLORS[deviceType];

      const entity = viewer.entities.add(
        new Entity({
          name: `ue-${ue.id}`,
          position: Cartesian3.fromDegrees(ue.longitude, ue.latitude, 0),
          billboard: {
            image: icon,
            width: 32,
            height: 32,
            verticalOrigin: VerticalOrigin.BOTTOM,
            heightReference: HeightReference.CLAMP_TO_GROUND,
            disableDepthTestDistance: Number.POSITIVE_INFINITY,
          },
          label: {
            text: label,
            font: "11px sans-serif",
            fillColor: Color.fromCssColorString(color),
            outlineColor: Color.BLACK,
            outlineWidth: 2,
            style: LabelStyle.FILL_AND_OUTLINE,
            pixelOffset: new Cartesian2(0, -38),
            heightReference: HeightReference.CLAMP_TO_GROUND,
            disableDepthTestDistance: Number.POSITIVE_INFINITY,
          },
        }),
      );
      entityRef.current.push(entity);
    }

    return () => {
      if (!viewer || viewer.isDestroyed()) return;
      entityRef.current.forEach((entity) => {
        try { viewer.entities.remove(entity); } catch { /* destroyed */ }
      });
      entityRef.current = [];
    };
  }, [viewer, ues, visible]);

  return null;
}
