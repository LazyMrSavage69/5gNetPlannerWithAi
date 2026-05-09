import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { createGNodeB, deleteGNodeB, listGNodeBs } from "../api/gnodeb";

export function useGNodeBs(projectId: string) {
  const queryClient = useQueryClient();

  const listQuery = useQuery({
    queryKey: ["gnodebs", projectId],
    queryFn: () => listGNodeBs(projectId),
    enabled: !!projectId,
  });

  const createMutation = useMutation({
    mutationFn: (payload: Parameters<typeof createGNodeB>[1]) =>
      createGNodeB(projectId, payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["gnodebs", projectId] }),
  });

  const deleteMutation = useMutation({
    mutationFn: (planId: string) => deleteGNodeB(planId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["gnodebs", projectId] }),
  });

  return { listQuery, createMutation, deleteMutation };
}
