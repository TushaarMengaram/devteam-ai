import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router";
import { App } from "@/App";
import { api, ApiError } from "@/api/client";
import type { Execution, Project } from "@/types";

vi.mock("@/api/client", async () => {
  const actual = await vi.importActual<typeof import("@/api/client")>("@/api/client");
  return {
    ...actual,
    api: {
      health: vi.fn(),
      listProjects: vi.fn(),
      createProject: vi.fn(),
      getProject: vi.fn(),
      updateProject: vi.fn(),
      deleteProject: vi.fn(),
      listWorkspaceFiles: vi.fn(),
      readWorkspaceFile: vi.fn(),
      createTask: vi.fn(),
      listExecutions: vi.fn(),
      getExecution: vi.fn(),
    },
  };
});

const project: Project = {
  project_id: "1af0df83-14ac-4a8d-8bf7-fb1c8d619899",
  name: "Orbit Console",
  description: "Internal tools for the support team.",
  workspace_path: "1af0df83-14ac-4a8d-8bf7-fb1c8d619899",
  status: "active",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-05T11:20:00Z",
};

const execution: Execution = {
  execution_id: "6f7211f0-03cc-4461-8b13-2f466db4ae35",
  project_id: project.project_id,
  user_request: "Add a keyboard shortcut for creating tickets.",
  status: "completed",
  iteration_count: 4,
  max_iterations: 10,
  last_error: null,
  result: {
    requirements: { summary: "Support agents can create tickets from the keyboard." },
    architecture: { architecture_style: "Layered web application" },
    qa_result: { status: "passed", summary: "All 8 tests passed.", total: 8, passed: 8, failures: [] },
    review_result: { action: "approved", summary: "Implementation approved.", reasoning: "No blocking findings.", issues: [] },
    tool_calls: [{ tool_name: "edit_file", result: { success: true } }],
    files_changed: ["src/shortcuts.ts"],
  },
  created_at: "2026-12-05T11:20:00Z",
  updated_at: "2026-12-05T11:24:00Z",
};

function renderApp(path = "/") {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[path]}><App /></MemoryRouter></QueryClientProvider>);
}

beforeEach(() => {
  vi.mocked(api.health).mockResolvedValue({ status: "ok" });
  vi.mocked(api.listProjects).mockResolvedValue([project]);
  vi.mocked(api.getProject).mockResolvedValue(project);
  vi.mocked(api.listExecutions).mockResolvedValue([execution]);
  vi.mocked(api.getExecution).mockResolvedValue(execution);
  vi.mocked(api.listWorkspaceFiles).mockResolvedValue({ project_id: project.project_id, path: ".", entries: [] });
  vi.mocked(api.readWorkspaceFile).mockResolvedValue({ project_id: project.project_id, path: "src/shortcuts.ts", start_line: 1, end_line: 2, total_lines: 2, content: "export const shortcut = 'n';\n" });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("DevTeam AI routes and screens", () => {
  it("shows a loading state while projects are being fetched", async () => {
    vi.mocked(api.listProjects).mockReturnValue(new Promise(() => {}));
    renderApp("/projects");
    expect(await screen.findByRole("status")).toHaveTextContent("Loading projects");
  });

  it("renders the dashboard from live project and execution data", async () => {
    renderApp();
    expect(await screen.findByRole("heading", { name: "Good work starts with a clear brief." })).toBeInTheDocument();
    expect(screen.getAllByText("Orbit Console")).toHaveLength(2);
    expect(screen.getByText("Add a keyboard shortcut for creating tickets.")).toBeInTheDocument();
    expect(screen.getByText("Backend connected")).toBeInTheDocument();
  });

  it("shows clear loading, empty, and API error states", async () => {
    vi.mocked(api.listProjects).mockResolvedValueOnce([]);
    renderApp();
    expect(await screen.findByText("Your first project starts here")).toBeInTheDocument();
    cleanup();

    vi.mocked(api.listProjects).mockRejectedValueOnce(new Error("API offline"));
    renderApp();
    expect(await screen.findByRole("alert")).toHaveTextContent("API offline");
  });

  it("creates a project and opens the assigned workspace", async () => {
    const user = userEvent.setup();
    vi.mocked(api.listProjects).mockResolvedValue([]);
    vi.mocked(api.createProject).mockResolvedValue(project);
    renderApp("/projects");

    await user.click(await screen.findByRole("button", { name: /new project/i }));
    fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "Orbit Console" } });
    fireEvent.change(screen.getByLabelText(/description/i), { target: { value: "Internal tools for the support team." } });
    await user.click(screen.getAllByRole("button", { name: "Create project" }).at(-1)!);

    await waitFor(() => expect(api.createProject).toHaveBeenCalled());
    expect(vi.mocked(api.createProject).mock.calls[0][0]).toEqual({ name: "Orbit Console", description: "Internal tools for the support team." });
    expect(await screen.findByText("Isolated project files")).toBeInTheDocument();
    expect(screen.getByText(project.workspace_path)).toBeInTheDocument();
  });

  it("submits a task against a project and opens the persisted execution", async () => {
    const user = userEvent.setup();
    vi.mocked(api.createTask).mockResolvedValue({
      execution_id: execution.execution_id,
      project_id: project.project_id,
      status: "completed",
      iteration_count: 4,
      last_decision: null,
      last_observation: null,
      last_error: null,
    });
    renderApp(`/projects/${project.project_id}`);

    fireEvent.change(await screen.findByLabelText("Development brief"), { target: { value: "Add keyboard ticket creation." } });
    fireEvent.change(screen.getByLabelText(/Focus/), { target: { value: "Add shortcut mapping" } });
    await user.click(screen.getByRole("button", { name: /run with devteam/i }));

    await waitFor(() => expect(api.createTask).toHaveBeenCalledWith(project.project_id, {
      user_request: "Add keyboard ticket creation.",
      current_task: "Add shortcut mapping",
      max_iterations: 10,
    }));
    expect(await screen.findByRole("heading", { name: "Agent results" })).toBeInTheDocument();
    expect(screen.getByText("Implementation approved.")).toBeInTheDocument();
    expect(screen.getAllByText("All 8 tests passed.")).toHaveLength(2);
    expect(screen.getByText("src/shortcuts.ts")).toBeInTheDocument();
  });

  it("shows actionable task errors and links to the persisted failed execution", async () => {
    const user = userEvent.setup();
    const failedExecution = { ...execution, status: "failed", last_error: "OpenAI rejected the configured API key." };
    vi.mocked(api.createTask).mockRejectedValue(new ApiError(
      "OpenAI rejected the configured API key. Verify API project access.",
      502,
      execution.execution_id,
    ));
    vi.mocked(api.getExecution).mockResolvedValue(failedExecution);
    renderApp(`/projects/${project.project_id}`);

    fireEvent.change(await screen.findByLabelText("Development brief"), { target: { value: "Add task handling." } });
    await user.click(screen.getByRole("button", { name: /run with devteam/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Verify API project access");
    await user.click(screen.getByRole("link", { name: "View persisted execution" }));

    expect(await screen.findByText("OpenAI rejected the configured API key.")).toBeInTheDocument();
    expect(screen.getAllByText("failed", { exact: true }).length).toBeGreaterThan(0);
  });

  it("browses workspace files and displays bounded file contents", async () => {
    const user = userEvent.setup();
    vi.mocked(api.listWorkspaceFiles).mockResolvedValue({ project_id: project.project_id, path: ".", entries: [{ name: "src", type: "directory" }, { name: "README.md", type: "file" }] });
    renderApp(`/projects/${project.project_id}?tab=files&file=src/shortcuts.ts`);
    expect(await screen.findByText("src")).toBeInTheDocument();
    expect(await screen.findByText(/export const shortcut/)).toBeInTheDocument();
    expect(api.readWorkspaceFile).toHaveBeenCalledWith(project.project_id, "src/shortcuts.ts");
    await user.click(screen.getByRole("button", { name: /refresh files/i }));
  });
});
