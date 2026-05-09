import { Play, Pause } from 'lucide-react';
import { useState } from 'react';

export function UESimulationTab() {
  const [isPlaying, setIsPlaying] = useState(false);
  const [ueCount, setUeCount] = useState(1000);

  return (
    <div className="p-4 space-y-4">
      <div className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
        <div className="text-[13px] text-white mb-3">Simulation Parameters</div>

        <div className="space-y-3">
          {/* UE Count */}
          <div>
            <label className="text-[11px] text-[#8B92A0] mb-1 block">UE Count</label>
            <input
              type="number"
              value={ueCount}
              onChange={(e) => setUeCount(Number(e.target.value))}
              className="w-full px-3 py-2 bg-[#0D0F12] border border-[#2A2F38] rounded text-[13px] text-white focus:outline-none focus:border-[#3B8AFF]"
            />
          </div>

          {/* Distribution */}
          <div>
            <label className="text-[11px] text-[#8B92A0] mb-1 block">Distribution</label>
            <select className="w-full px-3 py-2 bg-[#0D0F12] border border-[#2A2F38] rounded text-[13px] text-white focus:outline-none focus:border-[#3B8AFF]">
              <option>Uniform</option>
              <option>Poisson</option>
              <option>Manual</option>
            </select>
          </div>

          {/* Animate Button */}
          <button
            onClick={() => setIsPlaying(!isPlaying)}
            className="w-full px-3 py-2 bg-[#3B8AFF] text-white rounded hover:bg-[#3479E6] flex items-center justify-center gap-2 text-[13px]"
          >
            {isPlaying ? (
              <>
                <Pause className="w-4 h-4" />
                Pause
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                Animate
              </>
            )}
          </button>
        </div>
      </div>

      {/* Timeline Scrubber */}
      <div className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
        <div className="text-[13px] text-white mb-3">Timeline</div>
        <input
          type="range"
          min="0"
          max="100"
          defaultValue="0"
          className="w-full h-1 bg-[#2A2F38] rounded-lg appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-[#3B8AFF]"
        />
        <div className="flex items-center justify-between text-[11px] text-[#8B92A0] mt-2">
          <span>0:00</span>
          <span>5:00</span>
        </div>
      </div>
    </div>
  );
}
