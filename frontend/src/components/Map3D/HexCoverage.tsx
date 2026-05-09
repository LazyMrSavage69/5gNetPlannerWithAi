import { Color, Cartesian3, PolygonHierarchy } from "cesium";
import { Entity } from "resium";

type HexCoverageProps = {
  id: string;
  latitude: number;
  longitude: number;
  cellRadiusM: number;
  txPowerDbm: number;
  antennaGainDbi: number;
};

// ── Hex math helpers ──────────────────────────────────────────────────────────

function hexToRgb(hex: string, alpha: number): Color {
  const r = parseInt(hex.slice(1, 3), 16) / 255;
  const g = parseInt(hex.slice(3, 5), 16) / 255;
  const b = parseInt(hex.slice(5, 7), 16) / 255;
  return new Color(r, g, b, alpha);
}

/** Flat-top: convert axial (q,r) → pixel (x metres, y metres) */
function axialToMeters(q: number, r: number, size: number): { x: number; y: number } {
  return {
    x: size * (3 / 2) * q,
    y: size * (Math.sqrt(3) * r + (Math.sqrt(3) / 2) * q),
  };
}

/** Build 6 corners of a flat-top hex centred at (centerLat, centerLon) */
function hexCorners(
  centerLat: number,
  centerLon: number,
  radiusM: number,
): number[] {
  const degLatPerM = 1 / 111320;
  const degLonPerM = 1 / (111320 * Math.cos((centerLat * Math.PI) / 180));
  const coords: number[] = [];
  for (let i = 0; i < 6; i++) {
    const angle = (Math.PI / 3) * i; // flat-top: 0°,60°,120°…
    const dx = Math.cos(angle) * radiusM;
    const dy = Math.sin(angle) * radiusM;
    coords.push(centerLon + dx * degLonPerM, centerLat + dy * degLatPerM);
  }
  return coords;
}

// RSRP gradient: distance ratio → colour
const RING_COLORS  = ["#22c55e", "#86efac", "#eab308", "#f97316", "#ef4444", "#991b1b"];
const RING_OPACITIES = [0.45, 0.38, 0.32, 0.26, 0.20, 0.14];

/** Enumerate all hexes in rings 0..maxRing using axial coordinates */
function hexesInRings(maxRing: number): Array<{ q: number; r: number; ring: number }> {
  const results: Array<{ q: number; r: number; ring: number }> = [];
  // Ring 0 – center
  results.push({ q: 0, r: 0, ring: 0 });
  // Rings 1..maxRing
  const directions = [[1, 0],[0, 1],[-1, 1],[-1, 0],[0, -1],[1, -1]];
  for (let ring = 1; ring <= maxRing; ring++) {
    let q = ring;
    let r = -ring;
    for (const [dq, dr] of directions) {
      for (let step = 0; step < ring; step++) {
        results.push({ q, r, ring });
        q += dq;
        r += dr;
      }
    }
  }
  return results;
}

// ── Component ──────────────────────────────────────────────────────────────────

export function HexCoverage({
  id,
  latitude,
  longitude,
  cellRadiusM,
  txPowerDbm,
  antennaGainDbi,
}: HexCoverageProps) {
  // Hex size = cell radius divided by the number of rings so the full grid
  // fits inside the coverage area
  const MAX_RINGS = 3;
  const hexSize   = cellRadiusM / (MAX_RINGS + 0.5); // metres per hex

  const hexes = hexesInRings(MAX_RINGS);

  return (
    <>
      {hexes.map(({ q, r, ring }) => {
        const meters  = axialToMeters(q, r, hexSize);
        const degLat  = 1 / 111320;
        const degLon  = 1 / (111320 * Math.cos((latitude * Math.PI) / 180));

        const centerLat = latitude  + meters.y * degLat;
        const centerLon = longitude + meters.x * degLon;

        // Path-loss estimate (distance from macro gNB)
        const distM     = Math.sqrt(meters.x ** 2 + meters.y ** 2) + 1;
        const freqHz    = 3.5e9;
        const plFreeSpace = 20 * Math.log10((4 * Math.PI * distM * freqHz) / 3e8);
        const rsrp      = txPowerDbm + antennaGainDbi - plFreeSpace;

        // Color by ring (distance tier)
        const colorIdx = Math.min(ring, RING_COLORS.length - 1);
        const fill     = hexToRgb(RING_COLORS[colorIdx], RING_OPACITIES[colorIdx]);
        const border   = hexToRgb(RING_COLORS[colorIdx], ring === 0 ? 0.9 : 0.5);

        const corners = hexCorners(centerLat, centerLon, hexSize * 0.97); // tiny gap

        return (
          <Entity
            key={`${id}-hex-${q}-${r}`}
            polygon={{
              hierarchy: new PolygonHierarchy(Cartesian3.fromDegreesArray(corners)),
              material: fill,
              outline: true,
              outlineColor: border,
              height: 0,
            }}
            description={`Ring ${ring} | RSRP est. ${rsrp.toFixed(1)} dBm`}
          />
        );
      })}
    </>
  );
}
