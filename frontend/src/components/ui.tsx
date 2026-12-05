import type { ReactNode } from "react";

export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: ReactNode;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{description && <p>{description}</p>}</div>
      {action && <div className="page-heading-action">{action}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  const style = normalized === "completed" || normalized === "active" || normalized === "passed" || normalized === "approved"
    ? "success"
    : normalized === "running" || normalized === "pending"
      ? "running"
      : normalized === "failed" || normalized === "error" || normalized === "terminated" || normalized === "workspace_missing" || normalized === "changes_required"
        ? "danger"
        : "neutral";
  return <span className={`status-badge status-${style}`}><span className="status-dot" />{status.replaceAll("_", " ")}</span>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function LoadingView({ label = "Loading workspace data" }: { label?: string }) {
  return <div className="state-panel" role="status"><span className="spinner" /><span>{label}</span></div>;
}

export function ErrorView({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className="alert alert-error" role="alert"><span className="alert-symbol">!</span><span>{message}</span>{onRetry && <button className="button button-small button-quiet" onClick={onRetry}>Retry</button>}</div>;
}

export function EmptyView({ icon = "◇", title, description, action }: { icon?: string; title: string; description: string; action?: ReactNode }) {
  return <div className="empty-view"><span className="empty-icon" aria-hidden="true">{icon}</span><h3>{title}</h3><p>{description}</p>{action}</div>;
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

export function shortDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(new Date(value));
}

export function ProjectMark({ name }: { name: string }) {
  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
  return <span className="project-mark">{initials || "P"}</span>;
}
