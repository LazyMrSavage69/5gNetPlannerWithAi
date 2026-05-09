import { useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from "recharts";
import { Button } from "./UI/Button";
import { CoverageStats } from "../api/coverage";

type KPIDashboardProps = {
  projectId: string;
  coverageStats: CoverageStats | null;
  simulationHistory: Array<{
    created_at: string;
    mean_rsrp?: number;
    pct_above_minus80dbm?: number;
    mean_throughput_mbps?: number;
  }>;
  gnodebCount?: number;
  onExport?: () => void;
};

export function KPIDashboard({ 
  projectId, 
  coverageStats, 
  simulationHistory,
  gnodebCount = 0,
  onExport 
}: KPIDashboardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  // Format time for display (HH:mm)
  const formatTime = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleTimeString('en-US', { 
      hour: '2-digit', 
      minute: '2-digit',
      hour12: false 
    });
  };

  // Prepare chart data
  const chartData = simulationHistory.map(sim => ({
    time: formatTime(sim.created_at),
    mean_rsrp: sim.mean_rsrp || 0,
    coverage_pct: sim.pct_above_minus80dbm || 0,
    throughput_mbps: sim.mean_throughput_mbps || 0,
  }));

  const handleExport = async () => {
    try {
      // Fetch detailed results from API
      const response = await fetch(`/api/projects/${projectId}/results`);
      const data = await response.json();
      
      // Convert to CSV
      const headers = ['timestamp', 'mean_rsrp', 'median_sinr', 'mean_throughput_mbps', 'coverage_above_minus80dbm', 'coverage_holes_pct', 'handover_zones'];
      const csvRows = [
        headers.join(','),
        ...data.map((row: any) => [
          row.created_at,
          row.mean_rsrp || '',
          row.median_sinr || '',
          row.mean_throughput_mbps || '',
          row.pct_above_minus80dbm || '',
          row.coverage_holes_pct || '',
          row.handover_zones || ''
        ].join(','))
      ];
      
      const csvContent = csvRows.join('\n');
      const blob = new Blob([csvContent], { type: 'text/csv' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `kpi_export_${projectId}.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Export failed:', error);
    }
  };

  return (
    <div className={`border-t bg-background transition-all duration-300 ${isExpanded ? 'h-80' : 'h-10'}`}>
      {/* Header */}
      <div className="flex items-center justify-between p-2 border-b">
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          className="flex items-center gap-2 text-sm font-medium hover:text-muted-foreground transition-colors"
        >
          <span className={`transition-transform duration-300 ${isExpanded ? 'rotate-90' : ''}`}>
            ▶
          </span>
          KPI Dashboard
        </button>
        {onExport && (
          <Button
            variant="secondary"
            size="sm"
            onClick={handleExport}
            className="text-xs"
          >
            Export CSV
          </Button>
        )}
      </div>

      {/* Content */}
      {isExpanded && (
        <div className="p-4 h-72 overflow-auto">
          {/* Metric Cards */}
          <div className="grid grid-cols-6 gap-2 mb-4">
            <div className="bg-card rounded p-2 border">
              <p className="text-xs text-muted-foreground">Mean RSRP</p>
              <p className="text-sm font-bold text-blue-600">
                {coverageStats?.mean_rsrp != null ? `${coverageStats.mean_rsrp.toFixed(1)} dBm` : '— dBm'}
              </p>
            </div>
            <div className="bg-card rounded p-2 border">
              <p className="text-xs text-muted-foreground">Median SINR</p>
              <p className="text-sm font-bold text-green-600">
                {coverageStats?.median_sinr != null ? `${coverageStats.median_sinr.toFixed(1)} dB` : '— dB'}
              </p>
            </div>
            <div className="bg-card rounded p-2 border">
              <p className="text-xs text-muted-foreground">Mean Throughput</p>
              <p className="text-sm font-bold text-purple-600">
                {coverageStats?.throughput_estimate_mbps != null
                  ? `${coverageStats.throughput_estimate_mbps.toFixed(1)} Mbps`
                  : '— Mbps'}
              </p>
            </div>
            <div className="bg-card rounded p-2 border">
              <p className="text-xs text-muted-foreground">Coverage &gt;-80dBm</p>
              <p className="text-sm font-bold text-orange-600">
                {coverageStats?.pct_above_minus80dbm != null
                  ? `${coverageStats.pct_above_minus80dbm.toFixed(1)} %`
                  : '— %'}
              </p>
            </div>
            <div className="bg-card rounded p-2 border">
              <p className="text-xs text-muted-foreground">Coverage Holes</p>
              <p className="text-sm font-bold text-red-600">
                {coverageStats?.pct_above_minus80dbm != null
                  ? `${(100 - coverageStats.pct_above_minus80dbm).toFixed(1)} %`
                  : '— %'}
              </p>
            </div>
            <div className="bg-card rounded p-2 border">
              <p className="text-xs text-muted-foreground">Handover Zones</p>
              <p className="text-sm font-bold text-cyan-600">
                {gnodebCount > 1 ? gnodebCount - 1 : '0'}
              </p>
            </div>
          </div>

          {/* Line Chart */}
          {simulationHistory.length >= 2 ? (
            <div className="h-40">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <XAxis 
                    dataKey="time" 
                    stroke="#717182" 
                    tick={{ fontSize: 10 }}
                  />
                  <YAxis 
                    stroke="#717182" 
                    tick={{ fontSize: 10 }}
                  />
                  <Tooltip />
                  <Legend 
                    wrapperStyle={{ fontSize: '10px' }}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="mean_rsrp" 
                    stroke="#3b82f6" 
                    strokeWidth={2}
                    dot={false}
                    name="Mean RSRP (dBm)"
                  />
                  <Line 
                    type="monotone" 
                    dataKey="coverage_pct" 
                    stroke="#f97316" 
                    strokeWidth={2}
                    dot={false}
                    name="Coverage %"
                  />
                  <Line 
                    type="monotone" 
                    dataKey="throughput_mbps" 
                    stroke="#22c55e" 
                    strokeWidth={2}
                    dot={false}
                    name="Throughput (Mbps)"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-40 flex items-center justify-center text-muted-foreground text-sm">
              Run 2+ simulations to view trends
            </div>
          )}
        </div>
      )}
    </div>
  );
}
