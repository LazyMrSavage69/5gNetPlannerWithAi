import { Color, Cartesian2, Cartesian3, HeightReference } from "cesium";
import { Entity } from "resium";

// Device types and their corresponding lucide-react icons
export type DeviceType = "smartphone" | "laptop" | "wifi" | "car" | "monitor" | "tablet";

interface UserDevice {
  id: string;
  latitude: number;
  longitude: number;
  deviceType: DeviceType;
  rsrp: number;
  connectedGnbId: string;
  gnbLatitude: number;
  gnbLongitude: number;
}

interface UserDeviceLayerProps {
  devices: UserDevice[];
}

// SVG icons for different device types
function createDeviceIcon(deviceType: DeviceType): string {
  const icons = {
    smartphone: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
      <rect x="5" y="2" width="14" height="20" rx="2"/>
      <line x1="12" y1="18" x2="12" y2="18"/>
    </svg>`,
    laptop: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
      <rect x="2" y="7" width="20" height="12" rx="1"/>
      <path d="M2 17h20l-2 2H4z"/>
    </svg>`,
    wifi: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
      <path d="M5 12.55a11 11 0 0 1 14.08 0"/>
      <path d="M1.42 9a16 16 0 0 1 21.16 0"/>
      <path d="M8.53 16.11a6 6 0 0 1 6.95 0"/>
      <line x1="12" y1="20" x2="12" y2="20"/>
    </svg>`,
    car: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
      <path d="M5 17a2 2 0 1 0 4 0 2 2 0 0 0-4z"/>
      <path d="M15 17a2 2 0 1 0 4 0 2 2 0 0 0-4z"/>
      <path d="M5 17H3v-6l2-5h14l2 5v6h-2"/>
      <path d="M3 9h18"/>
    </svg>`,
    monitor: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
      <rect x="2" y="3" width="20" height="14" rx="2"/>
      <line x1="8" y1="21" x2="16" y2="21"/>
      <line x1="12" y1="17" x2="12" y2="21"/>
    </svg>`,
    tablet: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2">
      <rect x="4" y="2" width="16" height="20" rx="2"/>
      <line x1="12" y1="18" x2="12" y2="18"/>
    </svg>`
  };
  
  return `data:image/svg+xml;base64,${btoa(icons[deviceType])}`;
}

// Generate random user devices within coverage areas
export function generateUserDevices(
  gnbPositions: Array<{ id: string; latitude: number; longitude: number; txPowerDbm: number; antennaGainDbi: number }>,
  minUsersPerGnb: number = 5
): UserDevice[] {
  const deviceTypes: DeviceType[] = ["smartphone", "laptop", "wifi", "car", "monitor", "tablet"];
  const devices: UserDevice[] = [];
  
  gnbPositions.forEach((gnb) => {
    // Calculate coverage radius
    const maxRadius = Math.max(500, Math.min(5000, (gnb.txPowerDbm + gnb.antennaGainDbi) * 8));
    
    // Generate random number of users (minUsersPerGnb to minUsersPerGnb + 5)
    const userCount = minUsersPerGnb + Math.floor(Math.random() * 6);
    
    for (let i = 0; i < userCount; i++) {
      // Random position within coverage area using polar coordinates
      const r = maxRadius * Math.sqrt(Math.random());
      const theta = Math.random() * 2 * Math.PI;
      
      // Convert to lat/lon offsets
      const degLatPerM = 1 / 111320;
      const degLonPerM = 1 / (111320 * Math.cos((gnb.latitude * Math.PI) / 180));
      
      const latitude = gnb.latitude + r * Math.sin(theta) * degLatPerM;
      const longitude = gnb.longitude + r * Math.cos(theta) * degLonPerM;
      
      // Random device type
      const deviceType = deviceTypes[Math.floor(Math.random() * deviceTypes.length)];
      
      // Estimate RSRP based on distance from gNB (simplified model)
      const distanceRatio = r / maxRadius;
      const rsrp = -70 - (distanceRatio * 35) + (Math.random() * 10 - 5); // Add some variation
      
      devices.push({
        id: `user-${gnb.id}-${i}`,
        latitude,
        longitude,
        deviceType,
        rsrp,
        connectedGnbId: gnb.id,
        gnbLatitude: gnb.latitude,
        gnbLongitude: gnb.longitude
      });
    }
  });
  
  return devices;
}

export function UserDeviceLayer({ devices }: UserDeviceLayerProps) {
  if (!devices.length) return null;
  
  return (
    <>
      {devices.map((device) => (
        <Entity key={device.id}>
          {/* Connection line to serving gNB */}
          <Entity
            polyline={{
              positions: [
                Cartesian3.fromDegrees(device.longitude, device.latitude, 10),
                Cartesian3.fromDegrees(device.gnbLongitude, device.gnbLatitude, 15)
              ],
              material: Color.fromCssColorString("#10b981").withAlpha(0.6),
              width: 1,
              clampToGround: true
            }}
          />
          
          {/* User device marker */}
          <Entity
            position={Cartesian3.fromDegrees(device.longitude, device.latitude, 5)}
            billboard={{
              image: createDeviceIcon(device.deviceType),
              width: 24,
              height: 24,
              verticalOrigin: 0, // BOTTOM
              heightReference: HeightReference.CLAMP_TO_GROUND,
              disableDepthTestDistance: Number.POSITIVE_INFINITY
            }}
            label={{
              text: `${device.deviceType}: ${device.rsrp.toFixed(1)} dBm`,
              fillColor: Color.WHITE,
              showBackground: true,
              backgroundColor: Color.BLACK.withAlpha(0.8),
              pixelOffset: new Cartesian2(0, -30),
              horizontalOrigin: 0,
              font: "10px monospace",
              heightReference: HeightReference.CLAMP_TO_GROUND,
              scale: 0.8
            }}
            point={{
              pixelSize: 8,
              color: Color.fromCssColorString("#3b82f6").withAlpha(0.8),
              outlineColor: Color.WHITE,
              outlineWidth: 1,
              heightReference: HeightReference.CLAMP_TO_GROUND,
              disableDepthTestDistance: Number.POSITIVE_INFINITY,
            }}
          />
        </Entity>
      ))}
    </>
  );
}
