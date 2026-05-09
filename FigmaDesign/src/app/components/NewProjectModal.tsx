import { X, MapPin } from 'lucide-react';

interface NewProjectModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function NewProjectModal({ isOpen, onClose }: NewProjectModalProps) {
  if (!isOpen) return null;

  const frequencyBands = [
    { id: 'n77', label: 'n77 (3.3-4.2 GHz)', selected: true },
    { id: 'n78', label: 'n78 (3.3-3.8 GHz)', selected: true },
    { id: 'n41', label: 'n41 (2.5-2.7 GHz)', selected: false },
    { id: 'n79', label: 'n79 (4.4-5.0 GHz)', selected: false },
  ];

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50">
      <div className="bg-[#161A1F] border border-[#2A2F38] rounded-lg w-[600px] max-h-[80vh] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-[#2A2F38]">
          <h2 className="text-white">New Project</h2>
          <button
            onClick={onClose}
            className="text-[#8B92A0] hover:text-white transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-4 space-y-4 max-h-[60vh] overflow-y-auto">
          {/* Project Name */}
          <div>
            <label className="text-[13px] text-[#8B92A0] mb-2 block">Project Name</label>
            <input
              type="text"
              placeholder="e.g., Downtown Deployment Q2"
              className="w-full px-3 py-2 bg-[#0D0F12] border border-[#2A2F38] rounded text-[13px] text-white placeholder:text-[#4A5160] focus:outline-none focus:border-[#3B8AFF]"
            />
          </div>

          {/* City Search */}
          <div>
            <label className="text-[13px] text-[#8B92A0] mb-2 block">Location</label>
            <div className="relative">
              <MapPin className="absolute left-3 top-2.5 w-4 h-4 text-[#4A5160]" />
              <input
                type="text"
                placeholder="Search city or coordinates..."
                className="w-full pl-9 pr-3 py-2 bg-[#0D0F12] border border-[#2A2F38] rounded text-[13px] text-white placeholder:text-[#4A5160] focus:outline-none focus:border-[#3B8AFF]"
              />
            </div>
          </div>

          {/* Bounding Box */}
          <div>
            <label className="text-[13px] text-[#8B92A0] mb-2 block">Coverage Area</label>
            <div className="bg-[#0D0F12] border border-[#2A2F38] rounded p-4 h-48 flex items-center justify-center">
              <div className="text-center">
                <MapPin className="w-8 h-8 text-[#4A5160] mx-auto mb-2" />
                <div className="text-[13px] text-[#8B92A0]">
                  Click to draw bounding box on map
                </div>
              </div>
            </div>
          </div>

          {/* Frequency Band Selection */}
          <div>
            <label className="text-[13px] text-[#8B92A0] mb-2 block">Frequency Bands</label>
            <div className="space-y-2">
              {frequencyBands.map((band) => (
                <label
                  key={band.id}
                  className="flex items-center gap-3 p-3 bg-[#0D0F12] border border-[#2A2F38] rounded cursor-pointer hover:border-[#3B8AFF] transition-colors"
                >
                  <input
                    type="checkbox"
                    defaultChecked={band.selected}
                    className="w-4 h-4 rounded border-[#2A2F38] bg-[#0D0F12] checked:bg-[#3B8AFF] checked:border-[#3B8AFF]"
                  />
                  <span className="text-[13px] text-white">{band.label}</span>
                </label>
              ))}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 p-4 border-t border-[#2A2F38]">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-[#1E2329] text-white rounded hover:bg-[#252B33] text-[13px]"
          >
            Cancel
          </button>
          <button className="px-4 py-2 bg-[#3B8AFF] text-white rounded hover:bg-[#3479E6] text-[13px]">
            Create Project
          </button>
        </div>
      </div>
    </div>
  );
}
