import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router-dom";

import { compareScenarios, generateScenarios, listScenarios } from "../api/scenarios";
import { Button } from "../components/UI/Button";

export function ScenarioComparisonPage() {
  const { projectId = "" } = useParams();
  const queryClient = useQueryClient();

  const scenariosQuery = useQuery({
    queryKey: ["scenarios", projectId],
    queryFn: () => listScenarios(projectId),
    enabled: !!projectId,
  });

  const compareQuery = useQuery({
    queryKey: ["scenarios-compare", projectId],
    queryFn: () => compareScenarios(projectId),
    enabled: !!projectId,
  });

  const generateMutation = useMutation({
    mutationFn: () => generateScenarios(projectId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["scenarios", projectId] });
      await queryClient.invalidateQueries({ queryKey: ["scenarios-compare", projectId] });
    },
  });

  return (
    <div className="h-full overflow-auto bg-background p-4 text-foreground">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-xl font-semibold">Scenario Intelligence</h2>
        <Button onClick={() => generateMutation.mutate()} disabled={generateMutation.isPending}>
          {generateMutation.isPending ? "Generating..." : "Generate A/B/C Scenarios"}
        </Button>
      </div>

      <div className="rounded-lg border bg-card p-4 text-card-foreground shadow-sm">
        <h3 className="mb-3 text-lg font-semibold">KPI Comparison</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-muted-foreground">
                <th className="py-2">Scenario</th>
                <th>Coverage %</th>
                <th>SINR avg (dB)</th>
                <th>Antennas</th>
                <th>Cost Estimation</th>
              </tr>
            </thead>
            <tbody>
              {compareQuery.data?.comparison.map((row) => (
                <tr key={row.scenario} className="border-b">
                  <td className="py-2">{row.scenario}</td>
                  <td>{row.coverage_pct.toFixed(2)}</td>
                  <td>{row.avg_sinr_db.toFixed(2)}</td>
                  <td>{row.antenna_count}</td>
                  <td>{row.cost_estimation.toFixed(0)} €</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        {scenariosQuery.data?.scenarios.map((scenario) => (
          <div key={scenario.id} className="rounded-lg border bg-card p-4 text-card-foreground shadow-sm">
            <h4 className="font-semibold">{scenario.scenario_name}</h4>
            <p className="mt-2 text-sm text-muted-foreground">
              Coverage (&gt; -85): {Number(scenario.kpi_results.rsrp_above_minus85_pct || 0).toFixed(2)}%
            </p>
            <p className="text-sm text-muted-foreground">
              Avg SINR: {Number(scenario.kpi_results.avg_sinr_db || 0).toFixed(2)} dB
            </p>
            <p className="text-sm text-muted-foreground">
              Antennas: {Number(scenario.kpi_results.antenna_count || scenario.antenna_layout.length)}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
