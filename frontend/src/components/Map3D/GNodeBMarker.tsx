import { Cartesian2, Cartesian3, Color, HeightReference, PolylineArrowMaterialProperty, VerticalOrigin } from "cesium";
import { Entity, useCesium } from "resium";
import { CoverageRings } from "./CoverageRings";
import { HexCoverage } from "./HexCoverage";

type GNodeBMarkerProps = {
  id: string;
  latitude: number;
  longitude: number;
  selected?: boolean;
  azimuth?: number;
  kpiLabel?: string;
  txPowerDbm?: number;
  antennaGainDbi?: number;
  hexMode?: boolean;
  cellRadiusM?: number;
};

function createTowerIcon(selected: boolean): string {
  const ring = selected ? "#f59e0b" : "#38bdf8";
  const fill = selected ? "#1f2937" : "#0f172a";
  const glow = selected ? "#fde68a" : "#bfdbfe";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">
    <circle cx="24" cy="24" r="21" fill="${fill}" stroke="${ring}" stroke-width="3"/>
    <circle cx="24" cy="24" r="17" fill="none" stroke="${glow}" stroke-width="1.5" opacity="0.45"/>
    <path d="M24 10 L17 31 H21 L18.5 39 H29.5 L27 31 H31 Z" fill="#e2e8f0" stroke="#ffffff" stroke-width="1"/>
    <path d="M14 16 Q24 7 34 16" fill="none" stroke="${ring}" stroke-width="2" opacity="0.9"/>
    <path d="M10 12 Q24 0 38 12" fill="none" stroke="${glow}" stroke-width="1.8" opacity="0.65"/>
    <path d="M17 20 Q24 15 31 20" fill="none" stroke="${glow}" stroke-width="1.4" opacity="0.95"/>
    <rect x="15" y="33" width="18" height="4" rx="2" fill="${ring}" opacity="0.9"/>
    <text x="24" y="43" text-anchor="middle" font-size="7" fill="white" font-family="Arial" font-weight="bold">gNB</text>
  </svg>`;
  return `data:image/svg+xml;base64,${btoa(svg)}`;
}

export function GNodeBMarker({ id, latitude, longitude, selected, azimuth = 0, kpiLabel, txPowerDbm = 30, antennaGainDbi = 15, hexMode = false, cellRadiusM = 1200 }: GNodeBMarkerProps) {
  const toRad = (d: number) => d * Math.PI / 180;
  const bearing = toRad(azimuth);
  const lat2 = latitude + (2000 / 111320) * Math.cos(bearing);
  const lon2 = longitude + (2000 / (111320 * Math.cos(toRad(latitude)))) * Math.sin(bearing);

  // Validate coordinates
  if (!latitude || !longitude || isNaN(latitude) || isNaN(longitude)) {
    console.error('Invalid coordinates for GNodeBMarker:', { id, latitude, longitude });
    return null;
  }

  return (
    <>
      {hexMode ? (
        <HexCoverage
          id={id}
          latitude={latitude}
          longitude={longitude}
          cellRadiusM={cellRadiusM}
          txPowerDbm={txPowerDbm}
          antennaGainDbi={antennaGainDbi}
        />
      ) : (
        <CoverageRings
          id={id}
          latitude={latitude}
          longitude={longitude}
          txPowerDbm={txPowerDbm}
          antennaGainDbi={antennaGainDbi}
        />
      )}
      <Entity
        name={`gNodeB-${id}`}
        position={Cartesian3.fromDegrees(longitude, latitude, 0)}
        billboard={{
          image: createTowerIcon(!!selected),
          width: 44,
          height: 44,
          verticalOrigin: VerticalOrigin.BOTTOM,
          heightReference: HeightReference.CLAMP_TO_GROUND,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        }}
        point={{
          pixelSize: selected ? 16 : 12,
          color: selected ? Color.ORANGE.withAlpha(0.95) : Color.CYAN.withAlpha(0.95),
          outlineColor: Color.WHITE,
          outlineWidth: 2,
          heightReference: HeightReference.CLAMP_TO_GROUND,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        }}
        polyline={{
          positions: [
            Cartesian3.fromDegrees(longitude, latitude, 20),
            Cartesian3.fromDegrees(lon2, lat2, 20),
          ],
          material: new PolylineArrowMaterialProperty(
            selected ? Color.YELLOW.withAlpha(0.8) : Color.CYAN.withAlpha(0.6)
          ),
          width: 2,
        }}
        label={{
          text: kpiLabel || "gNB",
          fillColor: Color.WHITE,
          showBackground: true,
          backgroundColor: Color.BLACK.withAlpha(0.65),
          pixelOffset: new Cartesian2(30, -42),
          horizontalOrigin: 1, // RIGHT
          font: "11px monospace",
          heightReference: HeightReference.CLAMP_TO_GROUND,
        }}
      />
    </>
  );
}
