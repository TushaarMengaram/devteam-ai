import type {
  Execution,
  Project,
  ProjectInput,
  TaskInput,
  TaskResponse,
  WorkspaceFileContent,
  WorkspaceFiles,
} from "@/types";

export class ApiError extends Error {
  status: number;
  executionId?: string;

  constructor(message: string, status: number, executionId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.executionId = executionId;
  }
}

const apiBase = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${apiBase}${path}`, {
      ...init,
      headers: {
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError("Could not reach the DevTeam API. Check that the backend is running.", 0);
  }

  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") message = payload.detail;
      else if (Array.isArray(payload.detail)) {
        message = payload.detail
          .map((item) => typeof item === "object" && item && "msg" in item ? String(item.msg) : String(item))
          .join(" ");
      }
    } catch {
      // Keep the status-based message when the server returned no JSON body.
    }
    throw new ApiError(message, response.status, response.headers.get("X-Execution-ID") ?? undefined);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const id = (value: string) => encodeURIComponent(value);

export const api = {
  health: () => request<{ status: string }>("/health"),
  listProjects: () => request<Project[]>("/projects"),
  createProject: (input: ProjectInput) =>
    request<Project>("/projects", { method: "POST", body: JSON.stringify(input) }),
  getProject: (projectId: string) => request<Project>(`/projects/${id(projectId)}`),
  updateProject: (projectId: string, input: Partial<ProjectInput>) =>
    request<Project>(`/projects/${id(projectId)}`, { method: "PATCH", body: JSON.stringify(input) }),
  deleteProject: (projectId: string) =>
    request<void>(`/projects/${id(projectId)}`, { method: "DELETE" }),
  listWorkspaceFiles: (projectId: string, path = ".") =>
    request<WorkspaceFiles>(`/projects/${id(projectId)}/files?path=${encodeURIComponent(path)}`),
  readWorkspaceFile: (projectId: string, path: string, startLine = 1) =>
    request<WorkspaceFileContent>(
      `/projects/${id(projectId)}/files/content?path=${encodeURIComponent(path)}&start_line=${startLine}`,
    ),
  createTask: (projectId: string, input: TaskInput) =>
    request<TaskResponse>(`/projects/${id(projectId)}/tasks`, {
      method: "POST",
      body: JSON.stringify(input),
    }),
  listExecutions: (projectId: string, limit = 100) =>
    request<Execution[]>(`/projects/${id(projectId)}/executions?limit=${limit}`),
  getExecution: (projectId: string, executionId: string) =>
    request<Execution>(`/projects/${id(projectId)}/executions/${id(executionId)}`),
};
