export function CapacityTab() {
  const cellLoads = [
    { name: 'Alpha-1-S1', load: 45, status: 'normal' },
    { name: 'Alpha-1-S2', load: 52, status: 'normal' },
    { name: 'Alpha-1-S3', load: 38, status: 'normal' },
    { name: 'Alpha-2-S1', load: 78, status: 'warning' },
    { name: 'Alpha-2-S2', load: 91, status: 'critical' },
    { name: 'Beta-1-S1', load: 42, status: 'normal' },
    { name: 'Gamma-1-S1', load: 67, status: 'normal' },
    { name: 'Delta-1-S1', load: 34, status: 'normal' },
  ];

  const getLoadColor = (load: number, status: string) => {
    if (status === 'critical') return '#E24B4A';
    if (status === 'warning') return '#F5A623';
    return '#3B8AFF';
  };

  return (
    <div className="p-4">
      <div className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
        <div className="text-[13px] text-white mb-4">Cell Load Distribution</div>
        <div className="space-y-3">
          {cellLoads.map((cell, i) => (
            <div key={i}>
              <div className="flex items-center justify-between text-[11px] mb-1">
                <span className="text-[#8B92A0]">{cell.name}</span>
                <span
                  className="font-medium"
                  style={{ color: getLoadColor(cell.load, cell.status) }}
                >
                  {cell.load}%
                </span>
              </div>
              <div className="h-2 bg-[#0D0F12] rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{
                    width: `${cell.load}%`,
                    backgroundColor: getLoadColor(cell.load, cell.status),
                  }}
                />
              </div>
            </div>
          ))}
        </div>

        {/* Legend */}
        <div className="flex items-center gap-4 mt-4 pt-3 border-t border-[#2A2F38]">
          <div className="flex items-center gap-1.5">
            <div className="w-2 h-2 rounded-full bg-[#3B8AFF]" />
            <span className="text-[11px] text-[#8B92A0]">Normal</span>
          </div>
          <div className="flex items-center gap-1.5">
            <div className="w-2 h-2 rounded-full bg-[#F5A623]" />
            <span className="text-[11px] text-[#8B92A0]">Warning</span>
          </div>
          <div className="flex items-center gap-1.5">
            <div className="w-2 h-2 rounded-full bg-[#E24B4A]" />
            <span className="text-[11px] text-[#8B92A0]">Critical</span>
          </div>
        </div>
      </div>
    </div>
  );
}
