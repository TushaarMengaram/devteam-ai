import { useQueries, useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";

export const queryKeys = {
  projects: ["projects"] as const,
  project: (id: string) => ["projects", id] as const,
  files: (id: string, path: string) => ["projects", id, "files", path] as const,
  file: (id: string, path: string) => ["projects", id, "file", path] as const,
  executions: (id: string) => ["projects", id, "executions"] as const,
  execution: (projectId: string, executionId: string) =>
    ["projects", projectId, "executions", executionId] as const,
  health: ["health"] as const,
};

export function useProjects() {
  return useQuery({ queryKey: queryKeys.projects, queryFn: api.listProjects });
}

export function useProject(projectId: string) {
  return useQuery({
    queryKey: queryKeys.project(projectId),
    queryFn: () => api.getProject(projectId),
    enabled: Boolean(projectId),
  });
}

export function useProjectExecutions(projectId: string) {
  return useQuery({
    queryKey: queryKeys.executions(projectId),
    queryFn: () => api.listExecutions(projectId),
    enabled: Boolean(projectId),
  });
}

export function useExecution(projectId: string, executionId: string) {
  return useQuery({
    queryKey: queryKeys.execution(projectId, executionId),
    queryFn: () => api.getExecution(projectId, executionId),
    enabled: Boolean(projectId && executionId),
  });
}

export function useExecutionFeed() {
  const projects = useProjects();
  const executionQueries = useQueries({
    queries: (projects.data ?? []).map((project) => ({
      queryKey: queryKeys.executions(project.project_id),
      queryFn: () => api.listExecutions(project.project_id, 100),
    })),
  });
  const executions = executionQueries.flatMap((query) => query.data ?? []);
  executions.sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  return {
    projects: projects.data ?? [],
    executions,
    isLoading: projects.isLoading || executionQueries.some((query) => query.isLoading),
    error: projects.error ?? executionQueries.find((query) => query.error)?.error ?? null,
    refetch: projects.refetch,
  };
}
