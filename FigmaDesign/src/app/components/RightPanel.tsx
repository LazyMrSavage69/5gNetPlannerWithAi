import { useState } from 'react';
import { Activity, BarChart3, Radio, Users } from 'lucide-react';
import { CoverageTab } from './tabs/CoverageTab';
import { CapacityTab } from './tabs/CapacityTab';
import { UESimulationTab } from './tabs/UESimulationTab';
import { DigitalTwinTab } from './tabs/DigitalTwinTab';

type TabId = 'coverage' | 'capacity' | 'ue' | 'twin';

export function RightPanel() {
  const [activeTab, setActiveTab] = useState<TabId>('coverage');

  const tabs = [
    { id: 'coverage' as TabId, label: 'Coverage', icon: Radio },
    { id: 'capacity' as TabId, label: 'Capacity', icon: BarChart3 },
    { id: 'ue' as TabId, label: 'UE Sim', icon: Users },
    { id: 'twin' as TabId, label: 'Digital Twin', icon: Activity },
  ];

  return (
    <div className="w-[320px] bg-[#161A1F] border-l border-[#2A2F38] flex flex-col">
      {/* Tab Headers */}
      <div className="flex border-b border-[#2A2F38]">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex-1 flex items-center justify-center gap-1.5 py-3 text-[13px] border-b-2 transition-colors ${
                activeTab === tab.id
                  ? 'border-[#3B8AFF] text-white bg-[#1E2329]'
                  : 'border-transparent text-[#8B92A0] hover:text-white'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === 'coverage' && <CoverageTab />}
        {activeTab === 'capacity' && <CapacityTab />}
        {activeTab === 'ue' && <UESimulationTab />}
        {activeTab === 'twin' && <DigitalTwinTab />}
      </div>
    </div>
  );
}
