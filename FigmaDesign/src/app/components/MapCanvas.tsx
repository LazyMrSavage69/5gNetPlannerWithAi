import { MousePointer2, MapPin, Pentagon, Ruler, Layers } from 'lucide-react';
import { useState } from 'react';

export function MapCanvas() {
  const [activeTool, setActiveTool] = useState('select');
  const [activeLayer, setActiveLayer] = useState<string[]>(['rsrp']);

  const tools = [
    { id: 'select', icon: MousePointer2, label: 'Select' },
    { id: 'place', icon: MapPin, label: 'Place gNodeB' },
    { id: 'zone', icon: Pentagon, label: 'Draw Zone' },
    { id: 'measure', icon: Ruler, label: 'Measure' },
  ];

  const layers = [
    { id: 'rsrp', label: 'RSRP Heatmap' },
    { id: 'sinr', label: 'SINR Heatmap' },
    { id: 'ue', label: 'UE Layer' },
  ];

  const toggleLayer = (id: string) => {
    setActiveLayer((prev) =>
      prev.includes(id) ? prev.filter((l) => l !== id) : [...prev, id]
    );
  };

  return (
    <div className="flex-1 relative bg-[#0D0F12]">
      {/* Map Background */}
      <div className="absolute inset-0 opacity-30">
        <svg width="100%" height="100%" className="text-[#2A2F38]">
          <defs>
            <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path
                d="M 40 0 L 0 0 0 40"
                fill="none"
                stroke="currentColor"
                strokeWidth="0.5"
              />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#grid)" />
        </svg>
      </div>

      {/* Toolbar - Top Left */}
      <div className="absolute top-4 left-4 flex gap-1 bg-[#161A1F]/95 backdrop-blur border border-[#2A2F38] rounded p-1">
        {tools.map((tool) => {
          const Icon = tool.icon;
          return (
            <button
              key={tool.id}
              onClick={() => setActiveTool(tool.id)}
              className={`p-2 rounded transition-colors ${
                activeTool === tool.id
                  ? 'bg-[#3B8AFF] text-white'
                  : 'text-[#8B92A0] hover:text-white hover:bg-[#1E2329]'
              }`}
              title={tool.label}
            >
              <Icon className="w-5 h-5" />
            </button>
          );
        })}
      </div>

      {/* Layer Toggles - Top Right */}
      <div className="absolute top-4 right-4 flex gap-2">
        {layers.map((layer) => (
          <button
            key={layer.id}
            onClick={() => toggleLayer(layer.id)}
            className={`px-3 py-2 rounded text-[13px] transition-colors ${
              activeLayer.includes(layer.id)
                ? 'bg-[#3B8AFF] text-white'
                : 'bg-[#161A1F]/95 backdrop-blur border border-[#2A2F38] text-[#8B92A0] hover:text-white'
            }`}
          >
            {layer.label}
          </button>
        ))}
      </div>

      {/* RSRP Legend - Right Side */}
      <div className="absolute right-4 top-24 bg-[#161A1F]/95 backdrop-blur border border-[#2A2F38] rounded p-2 w-24">
        <div className="text-[11px] text-white mb-2">RSRP (dBm)</div>
        <div className="space-y-1">
          {[
            { label: '> -70', color: '#E24B4A' },
            { label: '-80', color: '#F5A623' },
            { label: '-90', color: '#10B981' },
            { label: '-100', color: '#00C9A0' },
            { label: '-110', color: '#3B82F6' },
            { label: '< -110', color: '#1E3A8A' },
          ].map((item, i) => (
            <div key={i} className="flex items-center gap-2">
              <div className="w-3 h-3 rounded" style={{ backgroundColor: item.color }} />
              <span className="text-[10px] text-[#8B92A0]">{item.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Sample gNodeB markers */}
      <div className="absolute top-1/2 left-1/3 transform -translate-x-1/2 -translate-y-1/2">
        <div className="relative group cursor-pointer">
          <div className="w-3 h-3 bg-[#3B8AFF] rounded-full animate-pulse" />
          <div className="absolute w-12 h-12 -top-5 -left-5 border-2 border-[#3B8AFF] rounded-full opacity-30" />

          {/* Tooltip */}
          <div className="absolute left-6 top-0 hidden group-hover:block bg-[#161A1F] border border-[#2A2F38] rounded p-3 w-48 z-10">
            <div className="text-[13px] text-white mb-2">Site Alpha 1</div>
            <div className="space-y-1 text-[11px]">
              <div className="flex justify-between">
                <span className="text-[#8B92A0]">Sectors:</span>
                <span className="text-white">3</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#8B92A0]">Avg RSRP:</span>
                <span className="text-white">-78 dBm</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#8B92A0]">Load:</span>
                <span className="text-white">45%</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="absolute top-2/3 left-1/2 transform -translate-x-1/2 -translate-y-1/2">
        <div className="w-3 h-3 bg-[#F5A623] rounded-full animate-pulse" />
        <div className="absolute w-12 h-12 -top-5 -left-5 border-2 border-[#F5A623] rounded-full opacity-30" />
      </div>

      {/* Status Bar - Bottom */}
      <div className="absolute bottom-0 left-0 right-0 bg-[#161A1F]/95 backdrop-blur border-t border-[#2A2F38] px-4 py-2">
        <div className="flex items-center justify-center gap-8 text-[11px]">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full bg-[#00C9A0]" />
            <span className="text-[#8B92A0]">Simulation:</span>
            <span className="text-white">Complete</span>
          </div>
          <div className="flex items-center gap-2">
            <Layers className="w-3 h-3 text-[#8B92A0]" />
            <span className="text-[#8B92A0]">Grid:</span>
            <span className="text-white">10m resolution</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[#8B92A0]">Last updated:</span>
            <span className="text-white">21 Apr 2026, 14:32</span>
          </div>
        </div>
      </div>
    </div>
  );
}
