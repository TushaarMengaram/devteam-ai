import { Link, useParams } from "react-router";
import { useExecution, useProject } from "@/api/queries";
import { Card, ErrorView, LoadingView, PageHeading, StatusBadge, formatDate } from "@/components/ui";

type JsonRecord = Record<string, unknown>;
const asRecord = (value: unknown): JsonRecord | null => value && typeof value === "object" && !Array.isArray(value) ? value as JsonRecord : null;
const asArray = (value: unknown): unknown[] => Array.isArray(value) ? value : [];
const text = (value: unknown, fallback = "") => typeof value === "string" ? value : fallback;

export function ExecutionPage() {
  const { projectId = "", executionId = "" } = useParams();
  const project = useProject(projectId);
  const execution = useExecution(projectId, executionId);

  if (project.isLoading || execution.isLoading) return <LoadingView label="Loading execution details" />;
  if (project.isError || execution.isError || !project.data || !execution.data) {
    const error = execution.error ?? project.error;
    return <ErrorView message={error instanceof Error ? error.message : "Execution could not be loaded for this project."} onRetry={() => void execution.refetch()} />;
  }

  const item = execution.data;
  const result = asRecord(item.result) ?? {};
  const tools = asArray(result.tool_calls).map(asRecord).filter((entry): entry is JsonRecord => entry !== null);
  const changedFiles = asArray(result.files_changed).filter((entry): entry is string => typeof entry === "string");
  const requirements = asRecord(result.requirements);
  const architecture = asRecord(result.architecture);
  const qa = asRecord(result.qa_result) ?? asRecord(result.test_results);
  const review = asRecord(result.review_result);

  return <div className="page-stack">
    <div className="back-link-row"><Link to={`/projects/${projectId}?tab=executions`}>← {project.data.name}</Link><span>/</span><span>Execution</span></div>
    <PageHeading eyebrow="PROJECT EXECUTION" title="Execution details" description={item.user_request} action={<div className="execution-heading-actions"><StatusBadge status={item.status} /><button className="button button-secondary" onClick={() => void execution.refetch()}>↻ Refresh</button></div>} />

    <div className="execution-summary-grid">
      <Card className="execution-summary-card"><span className="summary-icon summary-icon-command">⌘</span><div><span className="summary-label">STATUS</span><strong><StatusBadge status={item.status} /></strong></div></Card>
      <Card className="execution-summary-card"><span className="summary-icon summary-icon-loop">↻</span><div><span className="summary-label">ITERATIONS</span><strong>{item.iteration_count}<small> / {item.max_iterations}</small></strong></div></Card>
      <Card className="execution-summary-card"><span className="summary-icon summary-icon-clock">◷</span><div><span className="summary-label">STARTED</span><strong className="summary-date">{formatDate(item.created_at)}</strong></div></Card>
      <Card className="execution-summary-card"><span className="summary-icon summary-icon-clock">⟳</span><div><span className="summary-label">LAST UPDATED</span><strong className="summary-date">{formatDate(item.updated_at)}</strong></div></Card>
    </div>

    {item.last_error && <div className="alert alert-error execution-error"><span className="alert-symbol">!</span><div><strong>Execution reported an error</strong><p>{item.last_error}</p></div></div>}

    <div className="execution-detail-grid">
      <div className="execution-main-column">
        <Card className="section-card"><div className="section-heading"><div><div className="eyebrow">WORKFLOW OUTPUT</div><h2>Agent results</h2></div><span className="persisted-label"><span className="status-dot" /> Persisted result</span></div>
          <div className="agent-result-list">
            <AgentResult name="Product Manager" symbol="PM" result={requirements} summary={text(requirements?.summary, "No requirements were saved for this execution.")} />
            <AgentResult name="Architect" symbol="A" result={architecture} summary={text(architecture?.architecture_style, "No architecture result was saved.")} />
            <AgentResult name="Developer" symbol="DEV" result={changedFiles.length || tools.length ? {} : null} summary={changedFiles.length ? `${changedFiles.length} changed ${changedFiles.length === 1 ? "file" : "files"}` : `${tools.length} recorded tool ${tools.length === 1 ? "call" : "calls"}`} />
            <AgentResult name="QA" symbol="QA" result={qa} summary={text(qa?.summary, qa ? text(qa.status, "QA result saved") : "No QA result was saved.")} />
            <AgentResult name="Reviewer" symbol="R" result={review} summary={text(review?.summary, review ? text(review.action, "Review result saved") : "No review result was saved.")} />
          </div>
          <p className="activity-disclaimer">This view shows persisted workflow output. The backend does not currently stream live agent activity or expose a current stage.</p>
        </Card>

        {changedFiles.length > 0 && <Card className="section-card"><div className="section-heading"><div><div className="eyebrow">IMPLEMENTATION</div><h2>Files changed</h2></div><span className="muted-label">{changedFiles.length} files</span></div><div className="changed-file-list">{changedFiles.map((path) => <Link key={path} to={`/projects/${projectId}?tab=files&file=${encodeURIComponent(path)}`}><span className="file-entry-icon">⌘</span><code>{path}</code><span>Open in workspace ↗</span></Link>)}</div></Card>}

        <Card className="section-card"><div className="section-heading"><div><div className="eyebrow">TOOL HISTORY</div><h2>Tool calls</h2></div><span className="muted-label">{tools.length} recorded</span></div>{tools.length ? <div className="tool-call-list">{tools.map((tool, index) => { const observation = asRecord(tool.result); return <div className="tool-call-row" key={`${text(tool.tool_name, "tool")}-${index}`}><span className="tool-index">{String(index + 1).padStart(2, "0")}</span><div><strong>{text(tool.tool_name, "Tool call")}</strong><small>{text(observation?.error, observation?.success === false ? "Tool returned an error" : "Result recorded")}</small></div><span className={`tool-state ${observation?.success === false ? "tool-state-error" : ""}`}>{observation?.success === false ? "Failed" : "Recorded"}</span></div>; })}</div> : <div className="compact-empty">No tool call history is available for this execution.</div>}</Card>
      </div>

      <aside className="execution-side-column">
        <Card className="section-card execution-context-card"><div className="eyebrow">PROJECT CONTEXT</div><Link to={`/projects/${projectId}`} className="execution-project-link"><span className="project-mark">{project.data.name.slice(0, 1).toUpperCase()}</span><span><strong>{project.data.name}</strong><small>Open project workspace ↗</small></span></Link><div className="context-divider" /><div className="context-item"><span>Execution ID</span><code>{item.execution_id}</code></div><div className="context-item"><span>Project ID</span><code>{item.project_id}</code></div><div className="context-item"><span>Final status</span><StatusBadge status={item.status} /></div></Card>
        {qa && <Card className="section-card result-card"><div className="eyebrow">QUALITY ASSURANCE</div><h2>Test results</h2><div className="result-status-line"><StatusBadge status={text(qa.status, "unknown")} />{typeof qa.total === "number" && <span>{qa.passed as number}/{qa.total} passed</span>}</div>{typeof qa.summary === "string" && <p>{qa.summary}</p>}{asArray(qa.failures).length > 0 && <ul className="result-list">{asArray(qa.failures).map((failure, index) => <li key={index}>{String(failure)}</li>)}</ul>}</Card>}
        {review && <Card className="section-card result-card"><div className="eyebrow">CODE REVIEW</div><h2>Reviewer decision</h2><div className="result-status-line"><StatusBadge status={text(review.action, "unknown")} /></div>{typeof review.reasoning === "string" && <p>{review.reasoning}</p>}{asArray(review.issues).length > 0 && <ul className="review-issues">{asArray(review.issues).map((raw, index) => { const issue = asRecord(raw); return <li key={index}><strong>{text(issue?.severity, "issue")}</strong><span>{text(issue?.description)}</span></li>; })}</ul>}</Card>}
        <Card className="result-note-card"><span className="note-mark">✳</span><strong>Workflow data is saved</strong><p>Run details come from the persisted execution record. No live agent events are currently available.</p></Card>
      </aside>
    </div>
  </div>;
}

function AgentResult({ name, symbol, summary, result }: { name: string; symbol: string; summary: string; result: JsonRecord | null }) {
  const detail = result ? text(result.message, text(result.reasoning, "Result available")) : "Not recorded";
  return <div className={`agent-result ${result ? "agent-result-present" : ""}`}><span className={`agent-symbol agent-${symbol.toLowerCase()}`}>{symbol}</span><div className="agent-result-copy"><div className="agent-result-top"><strong>{name}</strong><span className={`agent-result-status ${result ? "agent-done" : "agent-missing"}`}>{result ? "Result saved" : "No result"}</span></div><p className="agent-summary">{summary}</p>{result && detail !== "Result available" && <p className="agent-detail">{detail}</p>}</div></div>;
}
