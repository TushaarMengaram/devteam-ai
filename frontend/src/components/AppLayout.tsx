import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { queryKeys } from "@/api/queries";

const navItems = [
  { to: "/", label: "Dashboard", icon: "◫", end: true },
  { to: "/projects", label: "Projects", icon: "▧", end: false },
  { to: "/executions", label: "Recent executions", icon: "◷", end: false },
];

function titleForPath(path: string) {
  if (path === "/") return "Dashboard";
  if (path === "/projects") return "Projects";
  if (path === "/executions") return "Recent executions";
  if (path.includes("/executions/")) return "Execution details";
  if (path.startsWith("/projects/")) return "Project workspace";
  return "DevTeam AI";
}

export function AppLayout() {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const location = useLocation();
  const health = useQuery({ queryKey: queryKeys.health, queryFn: api.health });
  const pageTitle = titleForPath(location.pathname);

  return (
    <div className="app-shell">
      <button
        className={`mobile-scrim ${mobileNavOpen ? "is-visible" : ""}`}
        aria-label="Close navigation"
        onClick={() => setMobileNavOpen(false)}
      />
      <aside className={`sidebar ${mobileNavOpen ? "sidebar-open" : ""}`}>
        <Link to="/" className="brand" onClick={() => setMobileNavOpen(false)}>
          <span className="brand-mark">D<span>.</span></span>
          <span className="brand-copy"><strong>DevTeam</strong><small>AI WORKSPACE</small></span>
        </Link>

        <div className="sidebar-label">WORKSPACE</div>
        <nav className="primary-nav" aria-label="Primary navigation">
          {navItems.map((item) => (
            <NavLink
              end={item.end}
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
              onClick={() => setMobileNavOpen(false)}
            >
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-status-card">
            <span className={`connection-led ${health.isSuccess ? "led-online" : health.isError ? "led-offline" : ""}`} />
            <div><strong>{health.isSuccess ? "Backend connected" : health.isError ? "Backend unavailable" : "Connecting to API"}</strong><small>{health.isSuccess ? "FastAPI is responding" : "Project data needs the API"}</small></div>
          </div>
          <div className="sidebar-footer"><span className="footer-orbit">✳</span><span>Built for thoughtful software</span></div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button className="icon-button mobile-menu-button" aria-label="Open navigation" onClick={() => setMobileNavOpen(true)}>
            <span aria-hidden="true">☰</span>
          </button>
          <div className="topbar-context"><span>DEVTEAM AI</span><span className="crumb-divider">/</span><strong>{pageTitle}</strong></div>
          <div className="topbar-right"><span className="topbar-environment"><span className="env-dot" />Local workspace</span><span className="avatar" aria-label="Developer workspace">D</span></div>
        </header>
        <main className="page-content"><Outlet /></main>
      </div>
    </div>
  );
}
