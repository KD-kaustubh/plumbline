import { ArrowRight, Camera } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { getChecks, getFlags, getLedger, type ItemVerdict, type LedgerLine, type StoredCheck } from "../api";
import { STATUS, Tag } from "../Tag";
import { PlumbLoader } from "../ui/PlumbLoader";
import { StatusBadge } from "../ui/StatusBadge";
import type { ShellContext } from "./Shell";

export const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const sameDay = (iso: string) => new Date(iso).toDateString() === new Date().toDateString();

/** Home base: what needs attention today, recent inspections, and the way into a new one. */
export function Dashboard() {
  const { project } = useOutletContext<ShellContext>();
  const [checks, setChecks] = useState<StoredCheck[] | null>(null);
  const [flags, setFlags] = useState<ItemVerdict[]>([]);
  const [lines, setLines] = useState<LedgerLine[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getChecks(100), getFlags(), getLedger()])
      .then(([c, f, l]) => { setChecks(c); setFlags(f); setLines(l); })
      .catch(() => setError("Could not load the dashboard. Check the connection and reload."));
  }, []);

  const holds = flags.filter((f) => STATUS[f.status].family === "HOLD");
  const reviews = flags.filter((f) => STATUS[f.status].family === "REVIEW");
  const complete = lines.length ? Math.round((lines.filter((l) => l.received >= l.ordered).length / lines.length) * 100) : 0;
  const name = project?.name.replace("project_", "Project ").replace(/\b\w/g, (c) => c.toUpperCase());
  const stats = [
    { k: "Inspections today", v: checks?.filter((c) => sameDay(c.at)).length ?? 0 },
    { k: "Open holds", v: holds.length, tone: holds.length ? "red" : "" },
    { k: "Waiting for review", v: reviews.length, tone: reviews.length ? "ask" : "" },
    { k: "Order lines delivered", v: `${complete}%` },
  ];

  return (
    <div className="dash">
      <header className="page-head page-head--row">
        <div>
          <h1>{name ?? "Your site"}</h1>
          <p className="page-sub">{new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}</p>
        </div>
        <Link className="btn btn--primary btn--big" to="/app/inspect"><Camera size={22} aria-hidden="true" /> New inspection</Link>
      </header>

      {error && <p className="app__error" role="alert">{error}</p>}
      {!checks && !error && <PlumbLoader small />}

      <dl className="kpis">
        {stats.map((s) => (
          <div key={s.k} className={`kpi surface${s.tone ? ` kpi--${s.tone}` : ""}`}>
            <dt>{s.k}</dt>
            <dd className="mono">{s.v}</dd>
          </div>
        ))}
      </dl>

      <div className="dash__cols">
        <section className="surface block" aria-labelledby="attn-h">
          <div className="block__head">
            <h2 id="attn-h">Needs attention</h2>
            <Link className="link" to="/app/board">Site board <ArrowRight size={16} aria-hidden="true" /></Link>
          </div>
          {flags.length === 0
            ? <p className="hint">Nothing open. Every item checked so far passed.</p>
            : <ul className="stack">{flags.slice(0, 3).map((v, i) => <li key={i}><Tag v={v} compact /></li>)}</ul>}
          {flags.length > 3 && <p className="hint">{flags.length - 3} more on the site board.</p>}
        </section>

        <section className="surface block" aria-labelledby="recent-h">
          <div className="block__head">
            <h2 id="recent-h">Recent inspections</h2>
            <Link className="link" to="/app/history">History <ArrowRight size={16} aria-hidden="true" /></Link>
          </div>
          {checks && checks.length === 0 && <p className="hint">No inspections yet. Start with a nameplate or packing slip.</p>}
          <ul className="rows">
            {checks?.slice(0, 5).map((c) => (
              <li key={c.check_id} className="row">
                <StatusBadge status={c.worst} />
                <span className="row__main">{c.verdicts.length} item{c.verdicts.length === 1 ? "" : "s"}{c.room_id ? ` in ${c.room_id}` : ""}</span>
                <span className="row__meta mono">{when(c.at)}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
