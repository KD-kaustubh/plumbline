import { useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { getProject, type Project } from "../api";
import { Mark } from "../Mark";
import "./app.css";

export type ShellContext = { project: Project | null; offline: boolean };

export function Shell() {
  const [project, setProject] = useState<Project | null>(null);
  const [offline, setOffline] = useState(false);
  useEffect(() => { getProject().then(setProject).catch(() => setOffline(true)); }, []);
  const name = project?.name.replace("project_", "Project ").replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <div className="app">
      <header className="tb">
        <Link to="/" className="tb__brand"><Mark size={24} /> Plumbline</Link>
        <dl className="tb__meta mono">
          <div><dt>Project</dt><dd>{name ?? "..."}</dd></div>
        </dl>
        <nav className="tb__tabs" aria-label="App">
          <NavLink end to="/app">Check</NavLink>
          <NavLink to="/app/board">Site board</NavLink>
        </nav>
      </header>
      <main className="app__main">
        {offline && <p className="app__error" role="alert">No connection to the checker. Make sure the laptop running Plumbline is on and the link is open.</p>}
        <Outlet context={{ project, offline } satisfies ShellContext} />
      </main>
    </div>
  );
}
