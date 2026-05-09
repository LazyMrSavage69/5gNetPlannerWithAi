export function DigitalTwinTab() {
  const metrics = [
    { label: 'Active UEs', value: '1,247', trend: [12, 18, 15, 22, 28, 25, 30] },
    { label: 'PDU Sessions', value: '892', trend: [8, 12, 10, 15, 18, 16, 20] },
    { label: 'DL Throughput', value: '2.4 Gbps', trend: [20, 25, 22, 28, 32, 30, 35] },
    { label: 'HO Success Rate', value: '99.2%', trend: [95, 96, 97, 98, 98, 99, 99] },
  ];

  return (
    <div className="p-4 space-y-3">
      {metrics.map((metric, i) => (
        <div key={i} className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
          <div className="text-[11px] text-[#8B92A0] mb-1">{metric.label}</div>
          <div className="flex items-center justify-between">
            <span className="text-xl text-white">{metric.value}</span>
            <div className="flex items-end gap-0.5 h-8">
              {metric.trend.map((height, j) => (
                <div
                  key={j}
                  className="w-1 bg-[#3B8AFF] rounded-t opacity-70"
                  style={{ height: `${(height / 40) * 100}%` }}
                />
              ))}
            </div>
          </div>
        </div>
      ))}

      {/* Live Status */}
      <div className="bg-[#1E2329] border border-[#2A2F38] rounded p-3">
        <div className="flex items-center gap-2 mb-2">
          <div className="w-2 h-2 rounded-full bg-[#00C9A0] animate-pulse" />
          <span className="text-[13px] text-white">Live Twin Active</span>
        </div>
        <div className="text-[11px] text-[#8B92A0]">
          Last sync: 2 seconds ago
          <br />
          Latency: 12ms
        </div>
      </div>
    </div>
  );
}
