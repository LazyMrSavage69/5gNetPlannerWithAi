import { Button } from "../UI/Button";
import { Badge } from "../UI/badge";
import { GNodeBPlan, Project } from "../../types";
import { CoverageStats } from "../../api/coverage";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DigitalTwinKpiPoint } from "../../api/digitalTwin";
import { InterferencePair, generateInterferencePairs } from "../Map3D/InterferenceLayer";

type SidebarProps = {
  project: Project | null;
  plans: GNodeBPlan[];
  onDeletePlan: (id: string) => void;
  onComputeCoverage: () => void;
  coveragePending: boolean;
  coverageStatusText: string;
  coverageStats: CoverageStats | null;
  heatmapMetric: "RSRP" | "RSRQ" | "SINR" | "Throughput";
  onMetricChange: (metric: "RSRP" | "RSRQ" | "SINR" | "Throughput") => void;
  heatmapVisible: boolean;
  onToggleHeatmap: () => void;
  heatmapOpacity: number;
  onHeatmapOpacityChange: (opacity: number) => void;
  thresholdDbm: number;
  onThresholdDbmChange: (value: number) => void;
  gridResolutionM: number;
  onGridResolutionChange: (value: number) => void;
  onOptimizePlacement: () => void;
  optimizePending: boolean;
  interferenceMatrix?: { cells: string[]; matrix: number[][]; max_interference_ratio?: number } | null;
  coverageProgressPct: number;
  onRunDynamicSimulation: () => void;
  dynamicPending: boolean;
  currentStep: number;
  totalSteps: number;
  onStepChange: (step: number) => void;
  onPlayToggle: () => void;
  isPlaying: boolean;
  kpiSeries: DigitalTwinKpiPoint[];
  showUes: boolean;
  onToggleUes: () => void;
  errorMessage?: string | null;
  selectedPlanId?: string | null;
  onSelectPlan?: (id: string) => void;
  environment: "urban" | "dense_urban" | "suburban" | "rural";
  onEnvironmentChange: (value: "urban" | "dense_urban" | "suburban" | "rural") => void;
  cellType: "macro" | "micro";
  onCellTypeChange: (value: "macro" | "micro") => void;
  heatmapMode: "radial" | "hex";
  onHeatmapModeChange: (value: "radial" | "hex") => void;
  cellRadiusM: number;
  onCellRadiusMChange: (value: number) => void;
  ueCount: number;
  onUeCountChange: (value: number) => void;
  onOpenReport: () => void;
};

export function Sidebar({
  project,
  plans,
  onDeletePlan,
  onComputeCoverage,
  coveragePending,
  coverageStatusText,
  coverageStats,
  heatmapMetric,
  onMetricChange,
  heatmapVisible,
  onToggleHeatmap,
  heatmapOpacity,
  onHeatmapOpacityChange,
  thresholdDbm,
  onThresholdDbmChange,
  gridResolutionM,
  onGridResolutionChange,
  onOptimizePlacement,
  optimizePending,
  interferenceMatrix,
  coverageProgressPct,
  onRunDynamicSimulation,
  dynamicPending,
  currentStep,
  totalSteps,
  onStepChange,
  onPlayToggle,
  isPlaying,
  kpiSeries,
  showUes,
  onToggleUes,
  errorMessage,
  selectedPlanId,
  onSelectPlan,
  environment,
  onEnvironmentChange,
  cellType,
  onCellTypeChange,
  heatmapMode,
  onHeatmapModeChange,
  cellRadiusM,
  onCellRadiusMChange,
  ueCount,
  onUeCountChange,
  onOpenReport,
}: SidebarProps) {
  return (
    <aside className="w-80 h-full overflow-y-auto overflow-x-hidden border-r bg-card p-4 text-card-foreground scrollbar-thin">
      <h2 className="text-lg font-semibold">Project</h2>
      <p className="mt-2 text-sm text-muted-foreground">
        City: <span className="font-medium text-card-foreground">{project?.city_name ?? "-"}</span>
      </p>
      <p className="mb-4 text-sm text-muted-foreground">
        ID: <span className="break-all text-xs text-muted-foreground">{project?.id ?? "-"}</span>
      </p>

      <h3 className="mb-2 text-md font-semibold">gNodeB Plans</h3>
      <div className="mb-3 space-y-2 rounded-md border bg-background p-2">
        <label className="text-xs font-medium text-emerald-400">Environment</label>
        <select
          value={environment}
          onChange={(event) => onEnvironmentChange(event.target.value as "urban" | "dense_urban" | "suburban" | "rural")}
          className="h-9 w-full rounded-md border border-emerald-700/60 bg-gray-900 px-2 text-sm font-medium text-white focus:border-emerald-500 focus:outline-none"
        >
          <option value="urban" className="bg-gray-900 text-white">Urban</option>
          <option value="dense_urban" className="bg-gray-900 text-white">Dense Urban</option>
          <option value="suburban" className="bg-gray-900 text-white">Suburban</option>
          <option value="rural" className="bg-gray-900 text-white">Rural</option>
        </select>
        <label className="text-xs font-medium text-emerald-400">Cell Type</label>
        <select
          value={cellType}
          onChange={(event) => onCellTypeChange(event.target.value as "macro" | "micro")}
          className="h-9 w-full rounded-md border border-emerald-700/60 bg-gray-900 px-2 text-sm font-medium text-white focus:border-emerald-500 focus:outline-none"
        >
          <option value="macro" className="bg-gray-900 text-white">Macro Cell</option>
          <option value="micro" disabled={environment === "suburban" || environment === "rural"} className="bg-gray-900 text-white">
            Micro Cell
          </option>
        </select>
      </div>
      {errorMessage ? (
        <p className="mb-2 rounded-md border border-red-500/40 bg-red-500/10 p-2 text-xs text-red-300">
          {errorMessage}
        </p>
      ) : null}
      <ul className="space-y-2">
        {plans.map((plan) => (
          <li
            key={plan.id}
            className={`rounded-md border bg-background p-2 ${selectedPlanId === plan.id ? "border-emerald-500" : ""}`}
          >
            <p className="text-xs text-muted-foreground">{plan.id}</p>
            <p className="text-sm">Pwr: {plan.tx_power_dbm} dBm</p>
            <p className="text-sm">Az/Tilt: {plan.azimuth} / {plan.tilt}</p>
            <Button
              variant="danger"
              className="mt-2 w-full"
              onClick={() => onDeletePlan(plan.id)}
            >
              Delete
            </Button>
          </li>
        ))}
      </ul>
      {plans.length === 0 ? (
        <p className="text-sm text-muted-foreground">Click on map to place a gNodeB.</p>
      ) : null}

      <div className="mt-6 border-t pt-4">
        <h3 className="mb-2 text-md font-semibold">Coverage Analysis</h3>
        <Button className="w-full" onClick={onComputeCoverage} disabled={coveragePending || plans.length === 0}>
          {coveragePending ? "Computing..." : "Compute Coverage"}
        </Button>
        {coveragePending ? (
          <div className="mt-2 space-y-2">
            <p className="text-xs text-muted-foreground">Task status: {coverageStatusText}</p>
            <div className="h-2 w-full rounded bg-muted">
              <div className="h-2 rounded bg-emerald-500 transition-all" style={{ width: `${coverageProgressPct}%` }} />
            </div>
            <p className="text-[11px] text-muted-foreground">{coverageProgressPct.toFixed(0)}% complete</p>
          </div>
        ) : null}
        <Button className="mt-2 w-full" variant="secondary" onClick={onToggleHeatmap}>
          {heatmapVisible ? "Hide Heatmap" : "Show Heatmap"}
        </Button>
        <div className="mt-3 space-y-2 rounded-md border bg-background p-2">
          <label className="text-xs text-muted-foreground">Coverage View</label>
          <div className="grid grid-cols-2 gap-2">
            <Button variant={heatmapMode === "radial" ? "primary" : "secondary"} onClick={() => onHeatmapModeChange("radial")}>
              Heatmap
            </Button>
            <Button variant={heatmapMode === "hex" ? "primary" : "secondary"} onClick={() => onHeatmapModeChange("hex")}>
              Hex View
            </Button>
          </div>
          <label className="text-xs text-muted-foreground">Cell Radius (m): {cellRadiusM}</label>
          <input
            className="w-full"
            type="range"
            min={100}
            max={5000}
            step={50}
            value={cellRadiusM}
            onChange={(event) => onCellRadiusMChange(Number(event.target.value))}
          />
        </div>

        <div className="mt-3 grid grid-cols-4 gap-2">
          {(["RSRP", "RSRQ", "SINR", "Throughput"] as const).map((metric) => (
            <Button
              key={metric}
              variant={heatmapMetric === metric ? "primary" : "secondary"}
              onClick={() => onMetricChange(metric)}
              size="sm"
            >
              {metric}
            </Button>
          ))}
        </div>

        <div className="mt-3 space-y-2">
          <label className="text-xs text-muted-foreground">Heatmap opacity: {heatmapOpacity.toFixed(2)}</label>
          <input
            className="w-full"
            type="range"
            min={0.1}
            max={1}
            step={0.05}
            value={heatmapOpacity}
            onChange={(event) => onHeatmapOpacityChange(Number(event.target.value))}
          />
        </div>

        <div className="mt-3 space-y-2">
          <label className="text-xs text-muted-foreground">Coverage threshold (dBm): {thresholdDbm}</label>
          <input
            className="w-full"
            type="range"
            min={-120}
            max={-60}
            step={1}
            value={thresholdDbm}
            onChange={(event) => onThresholdDbmChange(Number(event.target.value))}
          />
        </div>

        <div className="mt-3 space-y-2">
          <label className="text-xs text-muted-foreground">Grid resolution (m): {gridResolutionM}</label>
          <input
            className="w-full"
            type="range"
            min={5}
            max={50}
            step={1}
            value={gridResolutionM}
            onChange={(event) => onGridResolutionChange(Number(event.target.value))}
          />
        </div>

        {coverageStats ? (
          <div className="mt-3 space-y-1 text-xs text-muted-foreground">
            {coverageStats.rsrp_above_minus70_pct !== undefined ? (
              <p>Excellent (&gt; -70 dBm): {coverageStats.rsrp_above_minus70_pct.toFixed(2)}%</p>
            ) : null}
            {coverageStats.rsrp_above_minus85_pct !== undefined ? (
              <p>Good (&gt; -85 dBm): {coverageStats.rsrp_above_minus85_pct.toFixed(2)}%</p>
            ) : null}
            {coverageStats.pct_above_minus80dbm !== undefined ? (
              <p>&gt; -80 dBm: {coverageStats.pct_above_minus80dbm.toFixed(2)}%</p>
            ) : null}
            {coverageStats.pct_above_minus90dbm !== undefined ? (
              <p>&gt; -90 dBm: {coverageStats.pct_above_minus90dbm.toFixed(2)}%</p>
            ) : null}
            {coverageStats.rsrp_above_minus100_pct !== undefined ? (
              <p>Acceptable (&gt; -100 dBm): {coverageStats.rsrp_above_minus100_pct.toFixed(2)}%</p>
            ) : null}
            {coverageStats.pct_above_minus100dbm !== undefined ? (
              <p>&gt; -100 dBm: {coverageStats.pct_above_minus100dbm.toFixed(2)}%</p>
            ) : null}
            {coverageStats.avg_sinr_db !== undefined ? <p>Avg SINR: {coverageStats.avg_sinr_db.toFixed(2)} dB</p> : null}
            {coverageStats.median_sinr !== undefined ? <p>Median SINR: {coverageStats.median_sinr.toFixed(2)} dB</p> : null}
            {coverageStats.mean_rsrp !== undefined ? <p>Mean RSRP: {coverageStats.mean_rsrp.toFixed(2)} dBm</p> : null}
            {coverageStats.throughput_estimate_mbps !== undefined ? (
              <p>Shannon throughput: {coverageStats.throughput_estimate_mbps.toFixed(2)} Mbps</p>
            ) : null}
            {coverageStats.handover_zones !== undefined ? <p>Handover zones: {coverageStats.handover_zones}</p> : null}
          </div>
        ) : null}

        {/* Interference Statistics */}
        {plans.length >= 2 ? (
          <div className="mt-3 space-y-2 rounded-md border bg-background p-2">
            <p className="text-xs font-semibold text-muted-foreground">Interference Analysis</p>
            {(() => {
              const gnbData = plans.map(gnb => ({
                id: gnb.id,
                latitude: gnb.latitude || 0,
                longitude: gnb.longitude || 0,
                txPowerDbm: gnb.tx_power_dbm || 30,
                antennaGainDbi: gnb.antenna_gain_dbi || 15
              }));
              const interferencePairs = generateInterferencePairs(gnbData);
              
              if (interferencePairs.length === 0) {
                return <p className="text-xs text-muted-foreground">No significant interference detected</p>;
              }
              
              const highInterference = interferencePairs.filter(p => p.overlapPercentage >= 50);
              const mediumInterference = interferencePairs.filter(p => p.overlapPercentage >= 20 && p.overlapPercentage < 50);
              const lowInterference = interferencePairs.filter(p => p.overlapPercentage < 20);
              
              return (
                <div className="space-y-1 text-xs">
                  <div className="flex justify-between items-center">
                    <span>Total Pairs:</span>
                    <span>{interferencePairs.length}</span>
                  </div>
                  {highInterference.length > 0 && (
                    <div className="flex justify-between items-center">
                      <span>High Interference:</span>
                      <Badge variant="destructive" className="text-xs">
                        {highInterference.length}
                      </Badge>
                    </div>
                  )}
                  {mediumInterference.length > 0 && (
                    <div className="flex justify-between items-center">
                      <span>Medium Interference:</span>
                      <Badge variant="secondary" className="text-xs bg-orange-100 text-orange-800">
                        {mediumInterference.length}
                      </Badge>
                    </div>
                  )}
                  {lowInterference.length > 0 && (
                    <div className="flex justify-between items-center">
                      <span>Low Interference:</span>
                      <Badge variant="outline" className="text-xs">
                        {lowInterference.length}
                      </Badge>
                    </div>
                  )}
                  <div className="mt-2 space-y-1">
                    {interferencePairs.slice(0, 3).map((pair, idx) => (
                      <div key={idx} className="flex justify-between items-center">
                        <span className="text-muted-foreground">
                          {pair.gnb1Id.slice(0, 8)}-{pair.gnb2Id.slice(0, 8)}
                        </span>
                        <Badge 
                          variant={pair.overlapPercentage >= 50 ? "destructive" : pair.overlapPercentage >= 20 ? "secondary" : "outline"}
                          className="text-xs"
                        >
                          {pair.overlapPercentage.toFixed(0)}%
                        </Badge>
                      </div>
                    ))}
                    {interferencePairs.length > 3 && (
                      <p className="text-xs text-muted-foreground">+{interferencePairs.length - 3} more pairs...</p>
                    )}
                  </div>
                </div>
              );
            })()}
          </div>
        ) : null}

        <Button className="mt-3 w-full" variant="secondary" onClick={onOptimizePlacement} disabled={optimizePending}>
          {optimizePending ? "Optimizing..." : "Suggest Optimal Sites"}
        </Button>

        {interferenceMatrix && interferenceMatrix.cells.length > 0 ? (
          <div className="mt-3">
            <div className="rounded-md border bg-background p-2">
              <p className="mb-2 text-xs font-semibold text-muted-foreground">Interference Matrix</p>
              <div className="overflow-auto">
                <svg
                  width={interferenceMatrix.cells.length * 40 + 40}
                  height={interferenceMatrix.cells.length * 40 + 40}
                  className="text-[10px]"
                >
                  {/* Column headers */}
                  {interferenceMatrix.cells.map((cell, colIdx) => (
                    <text
                      key={`col-header-${colIdx}`}
                      x={colIdx * 40 + 50}
                      y={25}
                      textAnchor="middle"
                      className="fill-muted-foreground"
                      fontSize="10"
                    >
                      {cell.slice(0, 6)}
                    </text>
                  ))}
                  
                  {/* Row headers and cells */}
                  {interferenceMatrix.cells.map((cell, rowIdx) => (
                    <g key={`row-${rowIdx}`}>
                      {/* Row header */}
                      <text
                        x={35}
                        y={rowIdx * 40 + 55}
                        textAnchor="end"
                        className="fill-muted-foreground"
                        fontSize="10"
                      >
                        {cell.slice(0, 6)}
                      </text>
                      
                      {/* Matrix cells */}
                      {interferenceMatrix.cells.map((_, colIdx) => {
                        const value = interferenceMatrix.matrix[rowIdx]?.[colIdx] || 0;
                        const isSelf = rowIdx === colIdx;
                        let color = "#555555"; // Self-interference
                        
                        if (!isSelf) {
                          if (value < -10) color = "#3cb44b"; // Green
                          else if (value <= 0) color = "#f58231"; // Orange
                          else color = "#e6194b"; // Red
                        }
                        
                        return (
                          <g key={`cell-${rowIdx}-${colIdx}`}>
                            <rect
                              x={colIdx * 40 + 40}
                              y={rowIdx * 40 + 30}
                              width="40"
                              height="40"
                              fill={color}
                              stroke="#333"
                              strokeWidth="0.5"
                              className="hover:opacity-80 transition-opacity cursor-pointer"
                            >
                              <title>{`${interferenceMatrix.cells[rowIdx]} → ${interferenceMatrix.cells[colIdx]}: ${value.toFixed(1)} dB`}</title>
                            </rect>
                            <text
                              x={colIdx * 40 + 60}
                              y={rowIdx * 40 + 55}
                              textAnchor="middle"
                              fill="white"
                              fontSize="10"
                              fontWeight="bold"
                            >
                              {value.toFixed(0)}
                            </text>
                          </g>
                        );
                      })}
                    </g>
                  ))}
                </svg>
              </div>
            </div>
          </div>
        ) : (
          <div className="mt-3 rounded-md border bg-background p-2">
            <p className="text-xs text-muted-foreground">Run simulation to view interference matrix</p>
          </div>
        )}
      </div>

      <div className="mt-6 border-t pt-4">
        <h3 className="mb-2 text-md font-semibold">Digital Twin</h3>
        <label className="text-xs font-medium text-emerald-400">Number of Simulated UEs</label>
        <input
          className="mb-2 mt-1 h-9 w-full rounded-md border border-emerald-700/60 bg-gray-900 px-2 text-sm font-medium text-white focus:border-emerald-500 focus:outline-none"
          type="number"
          min={1}
          max={500}
          value={ueCount}
          onChange={(event) => onUeCountChange(Number(event.target.value))}
        />
        <Button className="w-full" onClick={onRunDynamicSimulation} disabled={dynamicPending || plans.length === 0}>
          {dynamicPending ? "Simulating..." : "Run Dynamic Simulation"}
        </Button>
        <Button className="mt-2 w-full" variant="secondary" onClick={onPlayToggle}>
          {isPlaying ? "Pause Timeline" : "Play Timeline"}
        </Button>
        <Button className="mt-2 w-full" variant="secondary" onClick={onToggleUes}>
          {showUes ? "Hide UE Dots" : "Show UE Dots"}
        </Button>
        <div className="mt-2">
          <input
            className="w-full"
            type="range"
            min={0}
            max={Math.max(totalSteps - 1, 0)}
            value={currentStep}
            onChange={(event) => onStepChange(Number(event.target.value))}
          />
          <p className="text-xs text-muted-foreground">
            Time step: {currentStep}/{Math.max(totalSteps - 1, 0)}
          </p>
        </div>
        <div className="mt-3 h-44 rounded-md border bg-background p-2">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={kpiSeries}>
              <XAxis dataKey="t" stroke="#717182" tick={{ fontSize: 10 }} />
              <YAxis stroke="#717182" tick={{ fontSize: 10 }} />
              <Tooltip />
              <Line type="monotone" dataKey="throughput_mbps" stroke="#22c55e" dot={false} />
              <Line type="monotone" dataKey="latency_ms" stroke="#f97316" dot={false} />
              <Line type="monotone" dataKey="coverage_pct" stroke="#3b82f6" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mt-6 border-t pt-4">
        <Button className="w-full" onClick={onOpenReport} variant="secondary">
          Generate Report
        </Button>
      </div>
    </aside>
  );
}
