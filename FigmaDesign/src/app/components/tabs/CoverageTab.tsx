export function CoverageTab() {
  const kpis = [
    { label: 'Coverage > -85 dBm', value: '94.2%', status: 'good' },
    { label: 'Coverage > -95 dBm', value: '98.7%', status: 'good' },
    { label: 'Median RSRP', value: '-78 dBm', status: 'good' },
    { label: 'Worst-case SINR', value: '8.2 dB', status: 'warning' },
  ];

  const rsrpDistribution = [
    { range: '< -110', count: 2, color: '#1E3A8A' },
    { range: '-110 to -100', count: 8, color: '#3B82F6' },
    { range: '-100 to -90', count: 24, color: '#00C9A0' },
    { range: '-90 to -80', count: 42, color: '#10B981' },
    { range: '-80 to -70', count: 18, color: '#F5A623' },
    { range: '> -70', count: 6, color: '#E24B4A' },
  ];

  const maxCount = Math.max(...rsrpDistribution.map((d) => d.count));

  return (
    <div className="p-4 space-y-4">
      {/* KPI Cards */}
      <div className="space-y-2">
        {kpis.map((kpi, i) => (
          <div key={i} className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
            <div className="text-[11px] text-[#8B92A0] mb-1">{kpi.label}</div>
            <div className="flex items-baseline gap-2">
              <span className="text-xl text-white">{kpi.value}</span>
              <div
                className={`w-2 h-2 rounded-full ${
                  kpi.status === 'good' ? 'bg-[#00C9A0]' : 'bg-[#F5A623]'
                }`}
              />
            </div>
          </div>
        ))}
      </div>

      {/* RSRP Distribution Histogram */}
      <div className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
        <div className="text-[13px] text-white mb-3">RSRP Distribution</div>
        <div className="space-y-2">
          {rsrpDistribution.map((item, i) => (
            <div key={i}>
              <div className="flex items-center justify-between text-[11px] mb-1">
                <span className="text-[#8B92A0]">{item.range} dBm</span>
                <span className="text-white">{item.count}%</span>
              </div>
              <div className="h-6 bg-[#0D0F12] rounded overflow-hidden">
                <div
                  className="h-full rounded transition-all"
                  style={{
                    width: `${(item.count / maxCount) * 100}%`,
                    backgroundColor: item.color,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
