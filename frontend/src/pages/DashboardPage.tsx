import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useForm } from "react-hook-form";

import { createProject, listProjects } from "../api/projects";
import { Button } from "../components/UI/Button";
import { Input } from "../components/UI/Input";

type FormValues = {
  city: string;
  centerLat: number;
  centerLon: number;
  spanDeg: number;
};

function buildBboxWkt(centerLat: number, centerLon: number, spanDeg: number) {
  const d = spanDeg / 2;
  const p1 = `${centerLon - d} ${centerLat - d}`;
  const p2 = `${centerLon + d} ${centerLat - d}`;
  const p3 = `${centerLon + d} ${centerLat + d}`;
  const p4 = `${centerLon - d} ${centerLat + d}`;
  return `POLYGON((${p1},${p2},${p3},${p4},${p1}))`;
}

export function DashboardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { register, handleSubmit } = useForm<FormValues>({
    defaultValues: { city: "", centerLat: 0, centerLon: 0, spanDeg: 0.12 },
  });

  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: listProjects,
  });

  const createMutation = useMutation({
    mutationFn: createProject,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["projects"] }),
  });

  const onCreate = handleSubmit(async (values) => {
    await createMutation.mutateAsync({
      city_name: values.city,
      bbox_wkt: buildBboxWkt(values.centerLat, values.centerLon, values.spanDeg),
    });
  });

  const chartData =
    projectsQuery.data?.reduce<Record<string, number>>((acc, project) => {
      acc[project.city_name] = (acc[project.city_name] || 0) + 1;
      return acc;
    }, {}) ?? {};

  return (
    <div className="h-full overflow-auto bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950 p-4 text-slate-100">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <form
          onSubmit={onCreate}
          className="space-y-2 rounded-lg border border-slate-700 bg-slate-900/80 p-4 text-slate-100 shadow-xl shadow-black/20 backdrop-blur-sm lg:col-span-1"
        >
          <h2 className="text-lg font-semibold">Create Project</h2>
          <Input
            label="City"
            className="border-slate-600 bg-slate-800 text-slate-100 placeholder:text-slate-400"
            {...register("city")}
          />
          <Input
            label="Center Latitude"
            type="number"
            step="0.0001"
            className="border-slate-600 bg-slate-800 text-slate-100 placeholder:text-slate-400"
            {...register("centerLat", { valueAsNumber: true })}
          />
          <Input
            label="Center Longitude"
            type="number"
            step="0.0001"
            className="border-slate-600 bg-slate-800 text-slate-100 placeholder:text-slate-400"
            {...register("centerLon", { valueAsNumber: true })}
          />
          <Input
            label="BBox Span (deg)"
            type="number"
            step="0.01"
            className="border-slate-600 bg-slate-800 text-slate-100 placeholder:text-slate-400"
            {...register("spanDeg", { valueAsNumber: true })}
          />
          <Button className="w-full" type="submit">
            Create
          </Button>
        </form>

        <div className="rounded-lg border border-slate-700 bg-slate-900/80 p-4 text-slate-100 shadow-xl shadow-black/20 backdrop-blur-sm lg:col-span-2">
          <h2 className="mb-2 text-lg font-semibold">Projects by City</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={Object.entries(chartData).map(([city, count]) => ({ city, count }))}
              >
                <XAxis dataKey="city" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" />
                <Tooltip />
                <Bar dataKey="count" fill="#38bdf8" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="mt-4 rounded-lg border border-slate-700 bg-slate-900/80 p-4 text-slate-100 shadow-xl shadow-black/20 backdrop-blur-sm">
        <h2 className="mb-3 text-lg font-semibold">Project List</h2>
        <div className="grid gap-2">
          {projectsQuery.data?.map((project) => (
            <div
              key={project.id}
              className="rounded-md border border-slate-700 bg-slate-800/70 p-3 text-left"
            >
              <p className="font-medium">{project.city_name}</p>
              <p className="text-xs text-slate-400">{project.id}</p>
              <div className="mt-2 flex gap-2">
                <Button onClick={() => navigate(`/projects/${project.id}/map`)}>Open Map</Button>
                <Button variant="secondary" onClick={() => navigate(`/projects/${project.id}/scenarios`)}>
                  Compare Scenarios
                </Button>
              </div>
            </div>
          ))}
          {projectsQuery.data?.length === 0 ? (
            <p className="text-sm text-slate-400">No projects yet.</p>
          ) : null}
        </div>
      </div>
    </div>
  );
}
