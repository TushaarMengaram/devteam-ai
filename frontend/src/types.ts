export type Project = {
  project_id: string;
  name: string;
  description: string | null;
  workspace_path: string;
  status: string;
  created_at: string;
  updated_at: string;
};

export type ProjectInput = {
  name: string;
  description?: string | null;
};

export type TaskInput = {
  user_request: string;
  current_task?: string;
  max_iterations: number;
};

export type TaskResponse = {
  execution_id: string;
  project_id: string;
  status: string;
  iteration_count: number;
  last_decision: Record<string, unknown> | null;
  last_observation: Record<string, unknown> | null;
  last_error: string | null;
};

export type WorkspaceEntry = {
  name: string;
  type: "file" | "directory";
};

export type WorkspaceFiles = {
  project_id: string;
  path: string;
  entries: WorkspaceEntry[];
};

export type WorkspaceFileContent = {
  project_id: string;
  path: string;
  start_line: number;
  end_line: number;
  total_lines: number;
  content: string;
};

export type Execution = {
  execution_id: string;
  project_id: string;
  user_request: string;
  status: string;
  iteration_count: number;
  max_iterations: number;
  last_error: string | null;
  result: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
};
