import { Camera, History as HistoryIcon, LayoutDashboard, PackageCheck, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useOutlet } from "react-router-dom";
import { getProject, type Project } from "../api";
import { Mark } from "../Mark";
import { Molten } from "../ui/Molten";
import { ThemeToggle } from "../ui/ThemeToggle";
import "./app.css";

export type ShellContext = { project: Project | null; offline: boolean };

const TABS: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/app/inspect", label: "Inspect", icon: Camera },
  { to: "/app/history", label: "History", icon: HistoryIcon },
  { to: "/app/board", label: "Site board", icon: PackageCheck },
];

function Tabs({ className }: { className: string }) {
  return (
    <nav className={className} aria-label="App">
      {TABS.map(({ to, label, icon: Icon, end }) => (
        <NavLink key={to} to={to} end={end}><Icon size={20} aria-hidden="true" /><span>{label}</span></NavLink>
      ))}
    </nav>
  );
}

export function Shell() {
  const [project, setProject] = useState<Project | null>(null);
  const [offline, setOffline] = useState(false);
  const location = useLocation();
  const still = useReducedMotion();
  useEffect(() => { getProject().then(setProject).catch(() => setOffline(true)); }, []);
  const outlet = useOutlet({ project, offline } satisfies ShellContext);

  return (
    <div className="app">
      <Molten />
      <header className="tb glass">
        <Link to="/" className="tb__brand" aria-label="Plumbline home"><Mark size={24} /> <span className="tb__name">Plumbline</span></Link>
        <Tabs className="tb__tabs" />
        <ThemeToggle />
      </header>
      <main className="app__main">
        {offline && <p className="app__error" role="alert">No connection to the checker. Make sure the laptop running Plumbline is on and the link is open.</p>}
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={location.pathname}
            initial={still ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={still ? undefined : { opacity: 0 }}
            transition={{ duration: 0.15 }}>
            {outlet}
          </motion.div>
        </AnimatePresence>
      </main>
      <Tabs className="tabbar glass" />
    </div>
  );
}
