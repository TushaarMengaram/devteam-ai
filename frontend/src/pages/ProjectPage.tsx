import type { FormEvent } from "react";
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "@/api/client";
import { queryKeys, useProject, useProjectExecutions } from "@/api/queries";
import { Card, EmptyView, ErrorView, LoadingView, PageHeading, ProjectMark, StatusBadge, formatDate } from "@/components/ui";

type ProjectTab = "overview" | "files" | "executions";

export function ProjectPage() {
  const { projectId = "" } = useParams();
  const [searchParams] = useSearchParams();
  const projectQuery = useProject(projectId);
  const executionsQuery = useProjectExecutions(projectId);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const initialTab = searchParams.get("tab");
  const [tab, setTab] = useState<ProjectTab>(initialTab === "files" || initialTab === "executions" ? initialTab : "overview");
  const [editing, setEditing] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const updateMutation = useMutation({
    mutationFn: (input: { name: string; description: string | null }) => api.updateProject(projectId, input),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.project(projectId) });
      await queryClient.invalidateQueries({ queryKey: queryKeys.projects });
      setEditing(false);
      setFeedback("Project details saved.");
    },
  });
  const deleteMutation = useMutation({
    mutationFn: () => api.deleteProject(projectId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.projects });
      navigate("/projects");
    },
    onError: (error) => setFeedback(error instanceof Error ? error.message : "Project could not be deleted."),
  });
  const taskMutation = useMutation({
    mutationFn: (input: { user_request: string; current_task?: string; max_iterations: number }) => api.createTask(projectId, input),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.executions(projectId) });
      navigate(`/projects/${projectId}/executions/${result.execution_id}`);
    },
    onError: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.executions(projectId) });
    },
  });

  if (projectQuery.isLoading) return <LoadingView label="Opening project workspace" />;
  if (projectQuery.isError || !projectQuery.data) return <ErrorView message={projectQuery.error instanceof Error ? projectQuery.error.message : "Project could not be loaded."} onRetry={() => void projectQuery.refetch()} />;
  const project = projectQuery.data;

  const submitTask = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    taskMutation.mutate({
      user_request: String(values.get("user_request")).trim(),
      current_task: String(values.get("current_task")).trim() || undefined,
      max_iterations: Number(values.get("max_iterations")),
    });
  };

  return (
    <div className="page-stack">
      <div className="back-link-row"><Link to="/projects">← Projects</Link><span>/</span><span>{project.name}</span></div>
      <PageHeading
        eyebrow="PROJECT WORKSPACE"
        title={<span className="heading-project"><ProjectMark name={project.name} />{project.name}</span>}
        description={project.description || "A private development workspace for your project."}
        action={<div className="heading-actions"><button className="button button-secondary" onClick={() => { setFeedback(null); setEditing((value) => !value); }}>{editing ? "Cancel edit" : "Edit project"}</button><button className="button button-danger-quiet" disabled={deleteMutation.isPending || executionsQuery.data?.length !== 0} title={executionsQuery.data?.length ? "Projects with execution history cannot be deleted." : "Delete project"} onClick={() => { if (window.confirm(`Delete ${project.name} and its workspace? This cannot be undone.`)) deleteMutation.mutate(); }}>{deleteMutation.isPending ? "Deleting…" : "Delete"}</button></div>}
      />

      {(feedback || updateMutation.isError || deleteMutation.isError) && <div className={feedback ? "alert alert-success" : "alert alert-error"} role="alert">{feedback || [updateMutation.error, deleteMutation.error].find(Boolean)?.message}</div>}
      {taskMutation.isError && <div className="alert alert-error" role="alert"><span className="alert-symbol">!</span><span>{taskMutation.error instanceof Error ? taskMutation.error.message : "The task could not be submitted."}{taskMutation.error instanceof ApiError && taskMutation.error.executionId && <> <Link to={`/projects/${projectId}/executions/${taskMutation.error.executionId}`}>View persisted execution</Link></>}</span></div>}

      {editing && <Card className="edit-project-card"><div className="section-heading"><div><div className="eyebrow">PROJECT SETTINGS</div><h2>Edit project</h2></div></div><form className="edit-project-form" onSubmit={(event) => { event.preventDefault(); const values = new FormData(event.currentTarget); updateMutation.mutate({ name: String(values.get("name")).trim(), description: String(values.get("description")).trim() || null }); }}><label className="form-label" htmlFor="edit-name">Name</label><input className="text-input" id="edit-name" name="name" required maxLength={100} defaultValue={project.name} /><label className="form-label" htmlFor="edit-description">Description</label><textarea className="text-input textarea-input" id="edit-description" name="description" rows={3} maxLength={5000} defaultValue={project.description ?? ""} /><div className="form-actions"><button className="button button-primary" disabled={updateMutation.isPending}>{updateMutation.isPending ? "Saving…" : "Save changes"}</button></div></form></Card>}

      <div className="project-tabs" role="tablist" aria-label="Project sections">
        {(["overview", "files", "executions"] as const).map((name) => <button key={name} role="tab" aria-selected={tab === name} className={`project-tab ${tab === name ? "project-tab-active" : ""}`} onClick={() => setTab(name)}>{name === "overview" ? "Overview" : name === "files" ? "Files" : <>Executions <span className="tab-count">{executionsQuery.data?.length ?? 0}</span></>}</button>)}
        <div className="project-tab-spacer" /><span className="project-tab-status"><StatusBadge status={project.status} /></span>
      </div>

      {tab === "overview" && <div className="project-overview-grid">
        <div className="project-overview-main">
          <Card className="workspace-info-card"><div className="card-title-line"><div><div className="eyebrow">ASSIGNED WORKSPACE</div><h2>Isolated project files</h2></div><span className="workspace-check">✓</span></div><p>Your agents can read and modify files in this workspace while staying within the project boundary.</p><div className="workspace-path-line"><span className="folder-glyph">▰</span><code>{project.workspace_path}</code><span className="relative-tag">PROJECT RELATIVE</span></div><div className="metadata-grid"><div><span>Created</span><strong>{formatDate(project.created_at)}</strong></div><div><span>Last updated</span><strong>{formatDate(project.updated_at)}</strong></div></div></Card>
          <Card className="section-card project-recent-card"><div className="section-heading"><div><div className="eyebrow">PROJECT ACTIVITY</div><h2>Recent executions</h2></div><button className="text-link text-button" onClick={() => setTab("executions")}>View history <span>→</span></button></div>{executionsQuery.isLoading ? <LoadingView label="Loading project history" /> : executionsQuery.isError ? <ErrorView message="Execution history could not be loaded." onRetry={() => void executionsQuery.refetch()} /> : executionsQuery.data?.length ? <div className="execution-list">{executionsQuery.data.slice(0, 4).map((execution) => <Link className="execution-row" key={execution.execution_id} to={`/projects/${projectId}/executions/${execution.execution_id}`}><span className={`execution-mark execution-mark-${execution.status}`}>⌘</span><span className="execution-row-copy"><strong>{execution.user_request}</strong><small>{formatDate(execution.created_at)} · {execution.iteration_count} iterations</small></span><StatusBadge status={execution.status} /><span className="row-chevron" aria-hidden="true">↗</span></Link>)}</div> : <EmptyView icon="◷" title="No runs for this project" description="Submit a task when you are ready to start building." />}</Card>
        </div>
        <Card className="task-card"><div className="task-card-heading"><span className="task-heading-icon">✳</span><div><div className="eyebrow">START A BUILD</div><h2>What should your team work on?</h2></div></div><p>Describe the outcome. The agents will plan, implement, test, and review inside this project's workspace.</p><form onSubmit={submitTask}><label className="form-label" htmlFor="task-request">Development brief</label><textarea className="text-input task-textarea" id="task-request" name="user_request" required minLength={3} rows={6} placeholder="Describe the change, feature, or problem to solve…" /><label className="form-label" htmlFor="current-task">Focus <span>Optional</span></label><input className="text-input" id="current-task" name="current_task" placeholder="A short implementation focus" /><label className="form-label" htmlFor="max-iterations">Iteration limit</label><select className="text-input select-input" id="max-iterations" name="max_iterations" defaultValue="10"><option value="5">5 iterations</option><option value="10">10 iterations</option><option value="20">20 iterations</option></select>{taskMutation.isPending && <div className="sync-progress" role="status"><span className="spinner spinner-small" />Workflow is running synchronously. Results will open when the backend returns.</div>}<button className="button button-primary button-wide" disabled={taskMutation.isPending}>{taskMutation.isPending ? "Working on your brief…" : <><span>Run with DevTeam</span><span aria-hidden="true">→</span></>}</button></form><div className="task-card-foot"><span>⌘</span> Uses the assigned workspace · No path needed</div></Card>
      </div>}

      {tab === "files" && <WorkspaceBrowser projectId={projectId} initialFile={searchParams.get("file")} />}
      {tab === "executions" && <Card className="section-card history-card"><div className="section-heading"><div><div className="eyebrow">WORKFLOW HISTORY</div><h2>All executions</h2></div></div>{executionsQuery.isLoading ? <LoadingView label="Loading execution history" /> : executionsQuery.isError ? <ErrorView message="Execution history could not be loaded." onRetry={() => void executionsQuery.refetch()} /> : executionsQuery.data?.length ? <div className="execution-list">{executionsQuery.data.map((execution) => <Link className="execution-row" key={execution.execution_id} to={`/projects/${projectId}/executions/${execution.execution_id}`}><span className={`execution-mark execution-mark-${execution.status}`}>⌘</span><span className="execution-row-copy"><strong>{execution.user_request}</strong><small>{formatDate(execution.created_at)} · {execution.iteration_count}/{execution.max_iterations} iterations</small></span><StatusBadge status={execution.status} /><span className="row-chevron" aria-hidden="true">↗</span></Link>)}</div> : <EmptyView icon="◷" title="No execution history" description="Completed and failed task runs will be saved here." />}</Card>}
    </div>
  );
}

function WorkspaceBrowser({ projectId, initialFile }: { projectId: string; initialFile: string | null }) {
  const initialParts = initialFile?.split(/[\\/]/).filter(Boolean) ?? [];
  const initialPath = initialParts.length > 1 ? initialParts.slice(0, -1).join("/") : ".";
  const [path, setPath] = useState(initialPath);
  const [selectedFile, setSelectedFile] = useState<string | null>(initialFile);
  const files = useQuery({ queryKey: queryKeys.files(projectId, path), queryFn: () => api.listWorkspaceFiles(projectId, path) });
  const content = useQuery({ queryKey: queryKeys.file(projectId, selectedFile ?? ""), queryFn: () => api.readWorkspaceFile(projectId, selectedFile!), enabled: Boolean(selectedFile) });
  const segments = path === "." ? [] : path.split(/[\\/]/).filter(Boolean);
  const goToSegment = (index: number) => setPath(index < 0 ? "." : segments.slice(0, index + 1).join("/"));

  return <div className="file-workspace">
    <Card className="file-explorer-card"><div className="file-explorer-heading"><div><div className="eyebrow">PROJECT FILES</div><h2>Workspace explorer</h2></div><button className="icon-button" aria-label="Refresh files" onClick={() => void files.refetch()}>↻</button></div><div className="file-breadcrumbs"><button onClick={() => setPath(".")}>⌂ Root</button>{segments.map((segment, index) => <span className="breadcrumb-segment" key={`${segment}-${index}`}><span>/</span><button onClick={() => goToSegment(index)}>{segment}</button></span>)}</div>{files.isLoading ? <LoadingView label="Reading workspace" /> : files.isError ? <ErrorView message={files.error instanceof Error ? files.error.message : "Workspace could not be read."} onRetry={() => void files.refetch()} /> : files.data?.entries.length ? <div className="file-entry-list">{files.data.entries.map((entry) => { const childPath = path === "." ? entry.name : `${path}/${entry.name}`; return <button className={`file-entry ${selectedFile === childPath ? "file-entry-selected" : ""}`} key={entry.name} onClick={() => entry.type === "directory" ? (setPath(childPath), setSelectedFile(null)) : setSelectedFile(childPath)}><span className={`file-entry-icon ${entry.type === "directory" ? "folder-entry" : ""}`}>{entry.type === "directory" ? "▰" : "⌘"}</span><span>{entry.name}</span>{entry.type === "directory" ? <span className="file-entry-meta">Folder <span>›</span></span> : <span className="file-entry-meta">Open</span>}</button>; })}</div> : <EmptyView icon="▤" title="This folder is empty" description="Files created or changed by the agents will show up here." />}</Card>
    <Card className="file-preview-card">{selectedFile ? <><div className="file-preview-heading"><div><div className="eyebrow">FILE PREVIEW</div><h2>{selectedFile}</h2></div><button className="icon-button" aria-label="Close file preview" onClick={() => setSelectedFile(null)}>×</button></div>{content.isLoading ? <LoadingView label="Opening file" /> : content.isError ? <ErrorView message={content.error instanceof Error ? content.error.message : "File could not be opened."} onRetry={() => void content.refetch()} /> : content.data && <><div className="code-meta"><span>{content.data.total_lines} lines</span><span>UTF-8 text preview</span></div><pre className="code-preview"><code>{content.data.content.split("\n").map((line, index) => <span className="code-line" key={index}><span className="line-number">{content.data!.start_line + index}</span><span>{line || " "}</span></span>)}</code></pre></>}</> : <EmptyView icon="⌘" title="Choose a file to inspect" description="Select a text file from the project workspace to preview its contents." />}</Card>
  </div>;
}
