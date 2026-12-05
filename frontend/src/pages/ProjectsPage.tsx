import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "@/api/client";
import { queryKeys, useProjects } from "@/api/queries";
import { Card, EmptyView, ErrorView, LoadingView, PageHeading, ProjectMark, StatusBadge, formatDate } from "@/components/ui";

export function ProjectsPage() {
  const query = useProjects();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [createOpen, setCreateOpen] = useState(searchParams.get("create") === "1");
  const [search, setSearch] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (searchParams.get("create") === "1") setCreateOpen(true);
  }, [searchParams]);

  const createMutation = useMutation({
    mutationFn: api.createProject,
    onSuccess: async (project) => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.projects });
      setSearchParams({}, { replace: true });
      navigate(`/projects/${project.project_id}`);
    },
    onError: (error) => setFeedback(error instanceof Error ? error.message : "Project could not be created."),
  });

  const projects = useMemo(() => (query.data ?? []).filter((project) =>
    `${project.name} ${project.description ?? ""}`.toLowerCase().includes(search.toLowerCase()),
  ), [query.data, search]);

  if (query.isLoading) return <LoadingView label="Loading projects" />;

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="WORKSPACE / PROJECTS"
        title="Projects"
        description="Each project gets a private workspace for your AI team to inspect, build, and validate code."
        action={<button className="button button-primary" onClick={() => { setFeedback(null); setCreateOpen(true); }}><span aria-hidden="true">＋</span> New project</button>}
      />

      {feedback && <ErrorView message={feedback} />}
      {query.isError && <ErrorView message={query.error instanceof Error ? query.error.message : "Projects could not be loaded."} onRetry={() => void query.refetch()} />}

      {query.data && query.data.length > 0 && <div className="project-toolbar"><div className="search-field"><span aria-hidden="true">⌕</span><input aria-label="Search projects" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search projects" /><kbd>⌘ K</kbd></div><span className="muted-label">{projects.length} {projects.length === 1 ? "project" : "projects"}</span></div>}

      {projects.length ? (
        <div className="projects-grid">
          {projects.map((project) => <Link to={`/projects/${project.project_id}`} className="project-card-link" key={project.project_id}>
            <Card className="project-card">
              <div className="project-card-top"><ProjectMark name={project.name} /><StatusBadge status={project.status} /></div>
              <h2>{project.name}</h2>
              <p>{project.description || "A focused workspace ready for a new development brief."}</p>
              <div className="project-card-bottom"><span><span className="folder-glyph">▰</span> Workspace assigned</span><span>Updated {formatDate(project.updated_at)}</span><b aria-hidden="true">↗</b></div>
            </Card>
          </Link>)}
        </div>
      ) : query.data && query.data.length === 0 ? (
        <Card><EmptyView icon="▧" title="No projects yet" description="Create your first project. DevTeam AI will provision a dedicated workspace automatically." action={<button className="button button-primary" onClick={() => setCreateOpen(true)}>Create project</button>} /></Card>
      ) : query.data ? (
        <Card><EmptyView title="No projects match" description="Try another search term or clear your filter." action={<button className="button button-quiet" onClick={() => setSearch("")}>Clear search</button>} /></Card>
      ) : null}

      {createOpen && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setCreateOpen(false); }}>
        <section className="modal-card" role="dialog" aria-modal="true" aria-labelledby="create-project-title">
          <div className="modal-top"><span className="modal-icon">＋</span><button className="icon-button" aria-label="Close dialog" onClick={() => setCreateOpen(false)}>×</button></div>
          <div className="eyebrow">NEW WORKSPACE</div><h2 id="create-project-title">Create a project</h2><p className="modal-description">A secure, isolated workspace will be assigned automatically.</p>
          <form onSubmit={(event) => { event.preventDefault(); const data = new FormData(event.currentTarget); createMutation.mutate({ name: String(data.get("name")).trim(), description: String(data.get("description")).trim() || null }); }}>
            <label className="form-label" htmlFor="project-name">Project name</label><input className="text-input" id="project-name" name="name" required maxLength={100} placeholder="e.g. Customer portal" autoFocus />
            <label className="form-label" htmlFor="project-description">Description <span>Optional</span></label><textarea className="text-input textarea-input" id="project-description" name="description" rows={3} maxLength={5000} placeholder="What are you building?" />
            {createMutation.isError && <div className="inline-error" role="alert">{createMutation.error instanceof ApiError ? createMutation.error.message : "Project could not be created."}</div>}
            <div className="modal-actions"><button type="button" className="button button-secondary" onClick={() => setCreateOpen(false)}>Cancel</button><button className="button button-primary" type="submit" disabled={createMutation.isPending}>{createMutation.isPending ? <><span className="spinner spinner-small" /> Creating…</> : "Create project"}</button></div>
          </form>
        </section>
      </div>}
    </div>
  );
}
