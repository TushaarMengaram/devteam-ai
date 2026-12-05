import { Link } from "react-router";
import { EmptyView, PageHeading } from "@/components/ui";

export function NotFoundPage() {
  return <div className="page-stack"><PageHeading eyebrow="NOT FOUND" title="This page isn’t in the workspace." description="The project or execution link may be invalid." /><div className="card"><EmptyView title="Nothing to show here" description="Return to your dashboard or browse your projects." action={<Link className="button button-secondary" to="/">Go to dashboard</Link>} /></div></div>;
}
