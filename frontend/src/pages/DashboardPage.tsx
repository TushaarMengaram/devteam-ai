import { Link } from "react-router";
import { useExecutionFeed } from "@/api/queries";
import { Card, EmptyView, ErrorView, LoadingView, PageHeading, ProjectMark, StatusBadge } from "@/components/ui";
import type { Project } from "@/types";

function ProjectRow({ project }: { project: Project }) {
  return (
    <Link className="project-row" to={`/projects/${project.project_id}`}>
      <ProjectMark name={project.name} />
      <span className="project-row-copy"><strong>{project.name}</strong><small>{project.description || "No project description"}</small></span>
      <StatusBadge status={project.status} />
      <span className="row-date"><ShortDate value={project.updated_at} /></span>
      <span className="row-chevron" aria-hidden="true">↗</span>
    </Link>
  );
}

function ShortDate({ value }: { value: string }) {
  return <span>{new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(new Date(value))}</span>;
}

export function DashboardPage() {
  const feed = useExecutionFeed();
  if (feed.isLoading) return <LoadingView label="Loading your development workspace" />;
  if (feed.error) return <ErrorView message={feed.error instanceof Error ? feed.error.message : "Unable to load the dashboard."} onRetry={() => void feed.refetch()} />;

  const recentProjects = [...feed.projects].sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at)).slice(0, 5);
  const completed = feed.executions.filter((item) => item.status === "completed").length;
  const attention = feed.executions.filter((item) => ["failed", "terminated"].includes(item.status)).length;

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="YOUR DEVELOPMENT SPACE"
        title="Good work starts with a clear brief."
        description="Bring a project into the workspace and let your AI team take it from requirements to reviewed code."
        action={<Link className="button button-primary" to="/projects?create=1"><span aria-hidden="true">＋</span> New project</Link>}
      />

      <div className="dashboard-hero">
        <div className="hero-grid-glow" />
        <div className="hero-copy"><div className="hero-kicker"><span className="hero-kicker-mark">✳</span> A TEAM THAT BUILDS WITH YOU</div><h2>From idea to implementation,<br /><em>one shared workspace.</em></h2><p>Describe what you need. DevTeam AI plans, builds, tests, and reviews inside an isolated project workspace.</p><Link to="/projects" className="hero-link">Explore projects <span aria-hidden="true">→</span></Link></div>
        <div className="agent-orbit" aria-label="Product manager, architect, developer, QA, and reviewer agents">
          <div className="orbit-ring orbit-ring-one" /><div className="orbit-ring orbit-ring-two" />
          <span className="orbit-center">D<span>AI</span></span>
          <span className="orbit-node node-pm">PM</span><span className="orbit-node node-arch">A</span><span className="orbit-node node-dev">DEV</span><span className="orbit-node node-qa">QA</span><span className="orbit-node node-review">R</span>
        </div>
      </div>

      <div className="stats-grid">
        <Card className="stat-card"><div className="stat-top"><span className="stat-icon stat-icon-green">▧</span><span className="stat-caption">ALL PROJECTS</span></div><strong className="stat-value">{feed.projects.length}</strong><span className="stat-foot">Across your workspace</span></Card>
        <Card className="stat-card"><div className="stat-top"><span className="stat-icon stat-icon-blue">◈</span><span className="stat-caption">READY WORKSPACES</span></div><strong className="stat-value">{feed.projects.filter((project) => project.status === "active").length}</strong><span className="stat-foot">Available for development</span></Card>
        <Card className="stat-card"><div className="stat-top"><span className="stat-icon stat-icon-mint">✓</span><span className="stat-caption">COMPLETED LATELY</span></div><strong className="stat-value">{completed}</strong><span className="stat-foot">Among recent executions</span></Card>
        <Card className="stat-card"><div className="stat-top"><span className="stat-icon stat-icon-amber">!</span><span className="stat-caption">NEEDS ATTENTION</span></div><strong className="stat-value">{attention}</strong><span className="stat-foot">Failed or terminated runs</span></Card>
      </div>

      <div className="dashboard-columns">
        <Card className="section-card">
          <div className="section-heading"><div><div className="eyebrow">YOUR WORK</div><h2>Recent projects</h2></div><Link to="/projects" className="text-link">All projects <span>→</span></Link></div>
          {recentProjects.length ? <div className="project-list">{recentProjects.map((project) => <ProjectRow key={project.project_id} project={project} />)}</div> : <EmptyView icon="▧" title="Your first project starts here" description="Create an isolated workspace and give your AI team a place to build." action={<Link to="/projects?create=1" className="button button-secondary">Create a project</Link>} />}
        </Card>

        <Card className="section-card recent-card">
          <div className="section-heading"><div><div className="eyebrow">ACTIVITY</div><h2>Recent executions</h2></div><Link to="/executions" className="text-link">View all <span>→</span></Link></div>
          {feed.executions.length ? <div className="execution-list">{feed.executions.slice(0, 5).map((execution) => {
            const project = feed.projects.find((item) => item.project_id === execution.project_id);
            return <Link className="execution-row" to={`/projects/${execution.project_id}/executions/${execution.execution_id}`} key={execution.execution_id}>
              <span className={`execution-mark execution-mark-${execution.status}`}>⌘</span><span className="execution-row-copy"><strong>{project?.name ?? "Project"}</strong><small>{execution.user_request}</small></span><StatusBadge status={execution.status} /><span className="execution-row-date"><ShortDate value={execution.created_at} /></span>
            </Link>;
          })}</div> : <EmptyView icon="◷" title="No executions yet" description="Task runs will appear here with their outcome and review details." />}
        </Card>
      </div>
      <div className="dashboard-footnote"><span>✳</span> Every project receives its own workspace. Your team works within its assigned files.</div>
    </div>
  );
}
