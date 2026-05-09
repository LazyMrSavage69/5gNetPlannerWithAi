import { Color, Cartesian2, Cartesian3, PolygonHierarchy } from "cesium";
import { Entity } from "resium";

interface InterferencePair {
  gnb1Id: string;
  gnb2Id: string;
  overlapPercentage: number;
  estimatedSinrDegradation: number;
  intersectionCenter: { latitude: number; longitude: number };
  intersectionPolygon: Array<{ latitude: number; longitude: number }>;
}

interface InterferenceLayerProps {
  gnodebs: Array<{
    id: string;
    latitude: number;
    longitude: number;
    txPowerDbm: number;
    antennaGainDbi: number;
  }>;
}

// Calculate distance between two points in meters
function calculateDistance(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371000; // Earth's radius in meters
  const dLat = (lat2 - lat1) * Math.PI / 180;
  const dLon = (lon2 - lon1) * Math.PI / 180;
  const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
    Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
    Math.sin(dLon/2) * Math.sin(dLon/2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
  return R * c;
}

// Calculate coverage radius for a gNodeB
function getCoverageRadius(txPowerDbm: number, antennaGainDbi: number): number {
  return Math.max(500, Math.min(5000, (txPowerDbm + antennaGainDbi) * 8));
}

// Calculate circle intersection area
function calculateCircleIntersection(
  center1Lat: number, center1Lon: number, radius1: number,
  center2Lat: number, center2Lon: number, radius2: number
): { overlapPercentage: number; intersectionPolygon: Array<{ latitude: number; longitude: number }> } | null {
  const distance = calculateDistance(center1Lat, center1Lon, center2Lat, center2Lon);
  
  // No intersection if circles are too far apart
  if (distance >= radius1 + radius2) {
    return null;
  }
  
  // Complete containment
  if (distance <= Math.abs(radius1 - radius2)) {
    const smallerRadius = Math.min(radius1, radius2);
    const overlapArea = Math.PI * smallerRadius * smallerRadius;
    const totalArea = Math.PI * radius1 * radius1 + Math.PI * radius2 * radius2 - overlapArea;
    const overlapPercentage = (overlapArea / totalArea) * 100;
    
    return {
      overlapPercentage,
      intersectionPolygon: [] // Simplified for complete containment
    };
  }
  
  // Partial intersection - calculate intersection points
  const a = (radius1 * radius1 - radius2 * radius2 + distance * distance) / (2 * distance);
  const h = Math.sqrt(radius1 * radius1 - a * a);
  
  // Convert to lat/lon offsets
  const degLatPerM = 1 / 111320;
  const degLonPerM = 1 / (111320 * Math.cos((center1Lat * Math.PI) / 180));
  
  // Midpoint between centers
  const midLat = center1Lat + (center2Lat - center1Lat) * (a / distance);
  const midLon = center1Lon + (center2Lon - center1Lon) * (a / distance);
  
  // Perpendicular offset
  const offsetLat = (h * (center2Lon - center1Lon) / distance) * degLatPerM;
  const offsetLon = (h * (center1Lat - center2Lat) / distance) * degLonPerM;
  
  // Intersection points
  const intersectionPolygon = [
    { latitude: midLat + offsetLat, longitude: midLon + offsetLon },
    { latitude: midLat - offsetLat, longitude: midLon - offsetLon }
  ];
  
  // Approximate overlap area calculation (simplified)
  const overlapArea = 2 * radius1 * radius1 * Math.acos(a / radius1) - 2 * a * h;
  const totalArea = Math.PI * radius1 * radius1 + Math.PI * radius2 * radius2 - overlapArea;
  const overlapPercentage = Math.min((overlapArea / totalArea) * 100, 100);
  
  return { overlapPercentage, intersectionPolygon };
}

// Estimate SINR degradation based on overlap
function estimateSinrDegradation(overlapPercentage: number): number {
  // Simplified model: more overlap = worse SINR
  if (overlapPercentage < 20) return overlapPercentage * 0.1; // < 2 dB
  if (overlapPercentage < 50) return 2 + (overlapPercentage - 20) * 0.15; // 2-6.5 dB
  return 6.5 + (overlapPercentage - 50) * 0.2; // > 6.5 dB
}

// Generate interference pairs
function generateInterferencePairs(gnodebs: InterferenceLayerProps['gnodebs']): InterferencePair[] {
  const pairs: InterferencePair[] = [];
  
  for (let i = 0; i < gnodebs.length; i++) {
    for (let j = i + 1; j < gnodebs.length; j++) {
      const gnb1 = gnodebs[i];
      const gnb2 = gnodebs[j];
      
      const radius1 = getCoverageRadius(gnb1.txPowerDbm, gnb1.antennaGainDbi);
      const radius2 = getCoverageRadius(gnb2.txPowerDbm, gnb2.antennaGainDbi);
      
      const intersection = calculateCircleIntersection(
        gnb1.latitude, gnb1.longitude, radius1,
        gnb2.latitude, gnb2.longitude, radius2
      );
      
      if (intersection && intersection.overlapPercentage > 5) { // Only show significant overlaps
        const sinrDegradation = estimateSinrDegradation(intersection.overlapPercentage);
        
        pairs.push({
          gnb1Id: gnb1.id,
          gnb2Id: gnb2.id,
          overlapPercentage: intersection.overlapPercentage,
          estimatedSinrDegradation: sinrDegradation,
          intersectionCenter: {
            latitude: (gnb1.latitude + gnb2.latitude) / 2,
            longitude: (gnb1.longitude + gnb2.longitude) / 2
          },
          intersectionPolygon: intersection.intersectionPolygon
        });
      }
    }
  }
  
  return pairs;
}

// Get interference color based on severity
function getInterferenceColor(overlapPercentage: number): { fill: Color; stroke: Color; opacity: number } {
  if (overlapPercentage < 20) {
    return { fill: Color.fromCssColorString("#f97316").withAlpha(0.2), stroke: Color.fromCssColorString("#f97316"), opacity: 0.2 };
  }
  if (overlapPercentage < 50) {
    return { fill: Color.fromCssColorString("#ef4444").withAlpha(0.3), stroke: Color.fromCssColorString("#ef4444"), opacity: 0.3 };
  }
  return { fill: Color.fromCssColorString("#991b1b").withAlpha(0.4), stroke: Color.fromCssColorString("#991b1b"), opacity: 0.4 };
}

export function InterferenceLayer({ gnodebs }: InterferenceLayerProps) {
  const interferencePairs = generateInterferencePairs(gnodebs);
  
  if (!interferencePairs.length) return null;
  
  return (
    <>
      {interferencePairs.map((pair, index) => {
        const colors = getInterferenceColor(pair.overlapPercentage);
        
        return (
          <Entity key={`interference-${index}`}>
            {/* Hatched interference overlay */}
            <Entity
              polygon={{
                hierarchy: new PolygonHierarchy(
                  pair.intersectionPolygon.map(point => 
                    Cartesian3.fromDegrees(point.longitude, point.latitude, 0)
                  )
                ),
                material: colors.fill,
                outline: true,
                outlineColor: colors.stroke,
                extrudedHeight: 0
              }}
            />
            
            {/* Warning icon at intersection center */}
            <Entity
              position={Cartesian3.fromDegrees(pair.intersectionCenter.longitude, pair.intersectionCenter.latitude, 20)}
              billboard={{
                image: createWarningIcon(),
                width: 32,
                height: 32,
                verticalOrigin: 0, // BOTTOM
                heightReference: 1, // CLAMP_TO_GROUND
                disableDepthTestDistance: Number.POSITIVE_INFINITY,
              }}
              label={{
                text: `SINR: -${pair.estimatedSinrDegradation.toFixed(1)} dB`,
                fillColor: Color.WHITE,
                showBackground: true,
                backgroundColor: Color.BLACK.withAlpha(0.8),
                pixelOffset: new Cartesian2(0, -40),
                horizontalOrigin: 0,
                font: "11px monospace",
                heightReference: 1,
              }}
            />
          </Entity>
        );
      })}
    </>
  );
}

function createWarningIcon(): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
    <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
    <line x1="12" y1="9" x2="12" y2="13"/>
    <line x1="12" y1="17" x2="12.01" y2="17"/>
  </svg>`;
  
  return `data:image/svg+xml;base64,${btoa(svg)}`;
}

// Export interference pairs data for sidebar display
export type { InterferencePair };
export { generateInterferencePairs };
