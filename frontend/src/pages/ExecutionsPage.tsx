import { Link } from "react-router";
import { useExecutionFeed } from "@/api/queries";
import { Card, EmptyView, ErrorView, LoadingView, PageHeading, StatusBadge, formatDate } from "@/components/ui";

export function ExecutionsPage() {
  const feed = useExecutionFeed();
  if (feed.isLoading) return <LoadingView label="Loading execution history" />;
  if (feed.error) return <ErrorView message={feed.error instanceof Error ? feed.error.message : "Execution history could not be loaded."} onRetry={() => void feed.refetch()} />;

  return <div className="page-stack">
    <PageHeading eyebrow="WORKSPACE / ACTIVITY" title="Recent executions" description="Project task runs and the outcomes returned by the development workflow." />
    <Card className="section-card history-card">
      <div className="section-heading"><div><div className="eyebrow">LATEST ACROSS PROJECTS</div><h2>Execution history</h2></div><span className="muted-label">{feed.executions.length} loaded</span></div>
      {feed.executions.length ? <div className="global-execution-table"><div className="table-head"><span>PROJECT / TASK</span><span>STATUS</span><span>ITERATIONS</span><span>STARTED</span><span /></div>{feed.executions.slice(0, 100).map((execution) => {
        const project = feed.projects.find((item) => item.project_id === execution.project_id);
        return <Link className="global-execution-row" key={execution.execution_id} to={`/projects/${execution.project_id}/executions/${execution.execution_id}`}><span className="global-execution-title"><span className={`execution-mark execution-mark-${execution.status}`}>⌘</span><span><strong>{execution.user_request}</strong><small>{project?.name ?? "Unknown project"}</small></span></span><span><StatusBadge status={execution.status} /></span><span className="table-iteration">{execution.iteration_count} <small>/ {execution.max_iterations}</small></span><span className="table-date">{formatDate(execution.created_at)}</span><span className="row-chevron">↗</span></Link>;
      })}</div> : <EmptyView icon="◷" title="No execution history" description="When you submit a development task, the result and review will appear here." action={<Link className="button button-secondary" to="/projects">Browse projects</Link>} />}
    </Card>
    <p className="data-note">History is loaded from each project because the backend keeps executions scoped to their project.</p>
  </div>;
}
