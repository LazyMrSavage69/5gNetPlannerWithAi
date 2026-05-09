import { useEffect, useState } from "react";
import { Cartesian2, Cartesian3, Color, HeightReference, PolygonHierarchy } from "cesium";
import { Entity } from "resium";

type SuggestedPoint = {
  lat: number;
  lon: number;
  gainPct: number;
  txPowerDbm?: number;
  antennaGainDbi?: number;
  heightM?: number;
};

type SuggestedSiteLayerProps = {
  points: SuggestedPoint[];
};

// ── Hex helpers ────────────────────────────────────────────────────────────────

function hexRingCoords(
  centerLat: number,
  centerLon: number,
  radiusM: number,
): number[] {
  const degLat = 1 / 111320;
  const degLon = 1 / (111320 * Math.cos((centerLat * Math.PI) / 180));
  const coords: number[] = [];
  for (let i = 0; i < 6; i++) {
    const angle = (Math.PI / 3) * i;
    coords.push(
      centerLon + Math.cos(angle) * radiusM * degLon,
      centerLat + Math.sin(angle) * radiusM * degLat,
    );
  }
  return coords;
}

/** Axial coords for all hexes in rings 0..maxRing */
function hexesInRings(maxRing: number) {
  const out: Array<{ q: number; r: number; ring: number }> = [{ q: 0, r: 0, ring: 0 }];
  const dirs = [[1,0],[0,1],[-1,1],[-1,0],[0,-1],[1,-1]];
  for (let ring = 1; ring <= maxRing; ring++) {
    let q = ring, r = -ring;
    for (const [dq, dr] of dirs) {
      for (let s = 0; s < ring; s++) {
        out.push({ q, r, ring });
        q += dq; r += dr;
      }
    }
  }
  return out;
}

function axialToMeters(q: number, r: number, size: number) {
  return {
    x: size * (3 / 2) * q,
    y: size * (Math.sqrt(3) * r + (Math.sqrt(3) / 2) * q),
  };
}

// Tower SVG icon (blinks to draw attention)
function towerIcon(pulse: boolean): string {
  const alpha = pulse ? "1" : "0.4";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">
    <circle cx="24" cy="24" r="22" fill="#7c3aed" opacity="${alpha}"/>
    <circle cx="24" cy="24" r="22" fill="none" stroke="#c4b5fd" stroke-width="2" opacity="${alpha}"/>
    <!-- Tower mast -->
    <line x1="24" y1="10" x2="24" y2="38" stroke="white" stroke-width="2.5" stroke-linecap="round" opacity="${alpha}"/>
    <!-- Cross arms -->
    <line x1="14" y1="16" x2="34" y2="16" stroke="white" stroke-width="2" stroke-linecap="round" opacity="${alpha}"/>
    <line x1="17" y1="22" x2="31" y2="22" stroke="white" stroke-width="2" stroke-linecap="round" opacity="${alpha}"/>
    <!-- Signal arcs -->
    <path d="M10 11 A16 16 0 0 1 38 11" fill="none" stroke="#c4b5fd" stroke-width="1.5" stroke-dasharray="3,2" opacity="${alpha}"/>
    <path d="M6 7 A20 20 0 0 1 42 7"  fill="none" stroke="#c4b5fd" stroke-width="1" stroke-dasharray="2,3" opacity="${alpha}"/>
    <!-- Plus badge -->
    <circle cx="38" cy="38" r="8" fill="#22c55e" opacity="${alpha}"/>
    <line x1="38" y1="33" x2="38" y2="43" stroke="white" stroke-width="2.5" stroke-linecap="round" opacity="${alpha}"/>
    <line x1="33" y1="38" x2="43" y2="38" stroke="white" stroke-width="2.5" stroke-linecap="round" opacity="${alpha}"/>
  </svg>`;
  return `data:image/svg+xml;base64,${btoa(svg)}`;
}

// ── Component ──────────────────────────────────────────────────────────────────

const COVERAGE_RADIUS_M = 600; // display hex footprint radius
const MAX_RINGS = 2;
const HEX_SIZE  = COVERAGE_RADIUS_M / (MAX_RINGS + 0.5);

const RING_FILL    = ["#8b5cf6", "#a78bfa", "#c4b5fd"];
const RING_OPACITY = [0.30, 0.20, 0.12];

export function SuggestedSiteLayer({ points }: SuggestedSiteLayerProps) {
  const [pulse, setPulse] = useState(true);

  useEffect(() => {
    const t = setInterval(() => setPulse((p) => !p), 500);
    return () => clearInterval(t);
  }, []);

  if (!points.length) return null;

  const iconOn  = towerIcon(true);
  const iconOff = towerIcon(false);

  return (
    <>
      {points.map((point, idx) => {
        const hexes = hexesInRings(MAX_RINGS);

        return (
          <Entity key={`suggested-group-${idx}`}>

            {/* ── Hexagonal coverage footprint ─────────────────────────── */}
            {hexes.map(({ q, r, ring }) => {
              const m = axialToMeters(q, r, HEX_SIZE);
              const degLat = 1 / 111320;
              const degLon = 1 / (111320 * Math.cos((point.lat * Math.PI) / 180));
              const cLat = point.lat + m.y * degLat;
              const cLon = point.lon + m.x * degLon;
              const corners = hexRingCoords(cLat, cLon, HEX_SIZE * 0.96);
              const ri = Math.min(ring, RING_FILL.length - 1);
              const c = RING_FILL[ri];
              const r2 = parseInt(c.slice(1,3),16)/255;
              const g2 = parseInt(c.slice(3,5),16)/255;
              const b2 = parseInt(c.slice(5,7),16)/255;
              const fillColor  = new Color(r2, g2, b2, RING_OPACITY[ri]);
              const borderColor = new Color(r2, g2, b2, pulse ? 0.8 : 0.3);

              return (
                <Entity
                  key={`suggested-hex-${idx}-${q}-${r}`}
                  polygon={{
                    hierarchy: new PolygonHierarchy(Cartesian3.fromDegreesArray(corners)),
                    material: fillColor,
                    outline: true,
                    outlineColor: borderColor,
                    height: 0,
                  }}
                />
              );
            })}

            {/* ── Tower marker ─────────────────────────────────────────── */}
            <Entity
              key={`suggested-marker-${idx}`}
              position={Cartesian3.fromDegrees(point.lon, point.lat, 30)}
              billboard={{
                image: pulse ? iconOn : iconOff,
                width: 48,
                height: 48,
                verticalOrigin: 0,
                heightReference: HeightReference.CLAMP_TO_GROUND,
                disableDepthTestDistance: Number.POSITIVE_INFINITY,
              }}
              point={{
                pixelSize: 18,
                color: Color.fromCssColorString("#7c3aed").withAlpha(pulse ? 0.95 : 0.4),
                outlineColor: Color.WHITE,
                outlineWidth: 2,
                heightReference: HeightReference.CLAMP_TO_GROUND,
                disableDepthTestDistance: Number.POSITIVE_INFINITY,
              }}
              label={{
                text: `+${point.gainPct.toFixed(1)}% cov.`,
                fillColor: Color.WHITE,
                showBackground: true,
                backgroundColor: Color.fromCssColorString("#7c3aed").withAlpha(0.85),
                pixelOffset: new Cartesian2(0, -58),
                horizontalOrigin: 0,
                font: "bold 11px sans-serif",
                heightReference: HeightReference.CLAMP_TO_GROUND,
                disableDepthTestDistance: Number.POSITIVE_INFINITY,
              }}
            />

          </Entity>
        );
      })}
    </>
  );
}
