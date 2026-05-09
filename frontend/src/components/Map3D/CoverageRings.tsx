import { Color, Cartesian3, PolygonHierarchy } from "cesium";
import { Entity } from "resium";

type CoverageRingsProps = {
  id: string;
  latitude: number;
  longitude: number;
  txPowerDbm: number;
  antennaGainDbi: number;
};

const RING_COLORS = [
  "#22c55e", // bright green
  "#84cc16", // yellow-green  
  "#eab308", // yellow
  "#f97316", // orange
  "#ef4444", // red
  "#991b1b", // dark red
];

const RING_OPACITIES = [0.3, 0.25, 0.2, 0.15, 0.12, 0.08];
const RING_FRACTIONS = [0.15, 0.30, 0.50, 0.70, 0.85, 1.0];

function hexToColor(hex: string, alpha: number): Color {
  const r = parseInt(hex.slice(1, 3), 16) / 255;
  const g = parseInt(hex.slice(3, 5), 16) / 255;
  const b = parseInt(hex.slice(5, 7), 16) / 255;
  return new Color(r, g, b, alpha);
}

export function CoverageRings({ id, latitude, longitude, txPowerDbm, antennaGainDbi }: CoverageRingsProps) {
  // Calculate max radius: (tx_power_dbm + antenna_gain_dbi) * 8, clamped between 500m and 5000m
  const maxRadius = Math.max(500, Math.min(5000, (txPowerDbm + antennaGainDbi) * 8));
  
  // Convert meters to degrees (approximate)
  const degLatPerM = 1 / 111320;
  const degLonPerM = 1 / (111320 * Math.cos((latitude * Math.PI) / 180));
  
  return (
    <>
      {RING_FRACTIONS.map((fraction, index) => {
        const radius = maxRadius * fraction;
        const radiusLat = radius * degLatPerM;
        const radiusLon = radius * degLonPerM;
        
        // Create circle points as Cartesian3 coordinates
        const positions: Cartesian3[] = [];
        for (let i = 0; i <= 64; i++) {
          const angle = (i / 64) * 2 * Math.PI;
          const lat = latitude + Math.sin(angle) * radiusLat;
          const lon = longitude + Math.cos(angle) * radiusLon;
          positions.push(Cartesian3.fromDegrees(lon, lat, 0));
        }
        
        const color = hexToColor(RING_COLORS[index], RING_OPACITIES[index]);
        const strokeColor = hexToColor(RING_COLORS[index], 1.0);
        
        return (
          <Entity 
            key={`${id}-ring-${index}`}
            polygon={{
              hierarchy: new PolygonHierarchy(positions),
              material: color,
              outline: true,
              outlineColor: strokeColor,
              extrudedHeight: 0,
            }}
          />
        );
      })}
    </>
  );
}
