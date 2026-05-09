import { ChevronDown, ChevronRight, Plus, Search, Radio } from 'lucide-react';
import { useState } from 'react';

interface GNodeB {
  id: string;
  name: string;
  status: 'active' | 'warning' | 'error';
  band: string;
}

const mockGNodeBs: GNodeB[] = [
  { id: 'gnb-001', name: 'Site Alpha 1', status: 'active', band: 'n78' },
  { id: 'gnb-002', name: 'Site Alpha 2', status: 'active', band: 'n78' },
  { id: 'gnb-003', name: 'Site Beta 1', status: 'warning', band: 'n41' },
  { id: 'gnb-004', name: 'Site Gamma 1', status: 'error', band: 'n78' },
  { id: 'gnb-005', name: 'Site Delta 1', status: 'active', band: 'n77' },
];

export function LeftSidebar() {
  const [expanded, setExpanded] = useState(true);
  const [selectedGNodeB, setSelectedGNodeB] = useState('gnb-001');

  const statusColors = {
    active: '#00C9A0',
    warning: '#F5A623',
    error: '#E24B4A',
  };

  return (
    <div className="w-[280px] bg-[#161A1F] border-r border-[#2A2F38] flex flex-col">
      {/* Project Tree */}
      <div className="flex-1 overflow-y-auto">
        <div className="p-3">
          <div className="flex items-center gap-2 text-[13px] text-[#8B92A0] mb-2">
            <button onClick={() => setExpanded(!expanded)}>
              {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            </button>
            <Radio className="w-4 h-4" />
            <span>Downtown Deployment Q2</span>
          </div>

          {expanded && (
            <div className="ml-6 space-y-1">
              {mockGNodeBs.map((gnb) => (
                <button
                  key={gnb.id}
                  onClick={() => setSelectedGNodeB(gnb.id)}
                  className={`w-full flex items-center gap-2 px-2 py-1.5 rounded text-[13px] hover:bg-[#1E2329] ${
                    selectedGNodeB === gnb.id ? 'bg-[#1E2329]' : ''
                  }`}
                >
                  <div
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: statusColors[gnb.status] }}
                  />
                  <span className="text-white flex-1 text-left">{gnb.name}</span>
                  <span className="px-1.5 py-0.5 bg-[#252B33] text-[#3B8AFF] rounded text-[11px]">
                    {gnb.band}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Search and Add */}
        <div className="p-3 border-t border-[#2A2F38]">
          <button className="w-full px-3 py-2 bg-[#3B8AFF] text-white rounded hover:bg-[#3479E6] flex items-center justify-center gap-2 text-[13px] mb-2">
            <Plus className="w-4 h-4" />
            Add gNodeB
          </button>
          <div className="relative">
            <Search className="absolute left-3 top-2.5 w-4 h-4 text-[#4A5160]" />
            <input
              type="text"
              placeholder="Filter sites..."
              className="w-full pl-9 pr-3 py-2 bg-[#0D0F12] border border-[#2A2F38] rounded text-[13px] text-white placeholder:text-[#4A5160] focus:outline-none focus:border-[#3B8AFF]"
            />
          </div>
        </div>
      </div>

      {/* Antenna Config Form */}
      <div className="border-t border-[#2A2F38] p-3 bg-[#0D0F12]">
        <div className="text-[13px] text-white mb-3">Antenna Configuration</div>
        <div className="space-y-3">
          <div>
            <label className="text-[11px] text-[#8B92A0] mb-1 block">Azimuth (°)</label>
            <input
              type="range"
              min="0"
              max="360"
              defaultValue="45"
              className="w-full h-1 bg-[#2A2F38] rounded-lg appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-[#3B8AFF]"
            />
            <div className="text-[11px] text-white mt-1">45°</div>
          </div>
          <div>
            <label className="text-[11px] text-[#8B92A0] mb-1 block">Tilt (°)</label>
            <input
              type="range"
              min="0"
              max="20"
              defaultValue="6"
              className="w-full h-1 bg-[#2A2F38] rounded-lg appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-[#3B8AFF]"
            />
            <div className="text-[11px] text-white mt-1">6°</div>
          </div>
          <div>
            <label className="text-[11px] text-[#8B92A0] mb-1 block">Power (dBm)</label>
            <input
              type="range"
              min="20"
              max="46"
              defaultValue="40"
              className="w-full h-1 bg-[#2A2F38] rounded-lg appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-[#3B8AFF]"
            />
            <div className="text-[11px] text-white mt-1">40 dBm</div>
          </div>
        </div>
      </div>
    </div>
  );
}
