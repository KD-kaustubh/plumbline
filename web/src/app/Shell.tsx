import { Camera, History as HistoryIcon, KeyRound, LayoutDashboard, PackageCheck, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, useLocation, useOutlet } from "react-router-dom";
import { AuthError, getProject, KEY_STORE, saveKey, type Project } from "../api";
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

/** Shown when the server has PLUMBLINE_API_KEY set and this browser has no key, or a wrong one. */
function KeyGate({ retry }: { retry: boolean }) {
  const [key, setKey] = useState("");
  const submit = (e: FormEvent) => { e.preventDefault(); if (key.trim()) { saveKey(key.trim()); window.location.reload(); } };
  return (
    <form className="panel surface keygate" onSubmit={submit} aria-labelledby="key-label">
      <label id="key-label" htmlFor="key" className="panel__label">Access key</label>
      <p className="page-sub">This checker is protected. Enter the key from whoever runs it; it stays in this browser.</p>
      <input id="key" type="password" autoComplete="current-password" value={key} onChange={(e) => setKey(e.target.value)} required />
      {retry && <p className="app__error" role="alert">That key was not accepted. Check it and try again.</p>}
      <button className="btn btn--ink" type="submit"><KeyRound size={20} aria-hidden="true" /> Unlock</button>
    </form>
  );
}

export function Shell() {
  const [project, setProject] = useState<Project | null>(null);
  const [offline, setOffline] = useState(false);
  const [problem, setProblem] = useState("");
  const [locked, setLocked] = useState<null | "new" | "retry">(null);
  const location = useLocation();
  const still = useReducedMotion();
  useEffect(() => {
    getProject().then(setProject).catch((e) => {
      if (e instanceof AuthError) {
        let had = false;
        try { had = !!localStorage.getItem(KEY_STORE); } catch { /* storage blocked */ }
        setLocked(had ? "retry" : "new");
      } else {
        setOffline(true);
        if (e instanceof Error && !(e instanceof TypeError)) setProblem(e.message);  // TypeError: fetch never reached the server
      }
    });
  }, []);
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
        {offline && <p className="app__error" role="alert">{problem || "No connection to the checker. Make sure the laptop running Plumbline is on and the link is open."}</p>}
        {locked ? <KeyGate retry={locked === "retry"} /> : <AnimatePresence mode="wait" initial={false}>
          <motion.div key={location.pathname}
            initial={still ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={still ? undefined : { opacity: 0 }}
            transition={{ duration: 0.15 }}>
            {outlet}
          </motion.div>
        </AnimatePresence>}
      </main>
      <Tabs className="tabbar glass" />
    </div>
  );
}
