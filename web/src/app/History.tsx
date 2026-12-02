import { ChevronDown, Search } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { useEffect, useMemo, useState } from "react";
import { getChecks, type ItemVerdict, type StoredCheck } from "../api";
import { STATUS, Tag, type Family } from "../Tag";
import { PlumbLoader } from "../ui/PlumbLoader";
import { StatusBadge } from "../ui/StatusBadge";
import { when } from "./Dashboard";
import { EvidenceSheet } from "./EvidenceSheet";

const FILTERS: ("ALL" | Family)[] = ["ALL", "HOLD", "REVIEW", "PASS"];

/** Every stored inspection: search by tag, PO, room or model text; filter by verdict; open one for its evidence. */
export function History() {
  const [checks, setChecks] = useState<StoredCheck[] | null>(null);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("ALL");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [open, setOpen] = useState<{ v: ItemVerdict; c: StoredCheck } | null>(null);

  useEffect(() => { getChecks(200).then(setChecks).catch(() => setError("Could not load the history. Check the connection and reload.")); }, []);

  const shown = useMemo(() => (checks ?? []).filter((c) => {
    if (filter !== "ALL" && (!c.worst || STATUS[c.worst].family !== filter)) return false;
    if (!q.trim()) return true;
    const hay = [c.room_id, ...c.verdicts.flatMap((v) => [v.tag, v.po_ref, ...v.findings.map((f) => f.message)])].join(" ").toLowerCase();
    return q.toLowerCase().split(/\s+/).every((w) => hay.includes(w));
  }), [checks, q, filter]);

  return (
    <div className="history">
      <header className="page-head">
        <h1>Inspection history</h1>
        <p className="page-sub">Every check, newest first. Search by tag, PO, room or model.</p>
      </header>

      <div className="filters surface">
        <label className="search">
          <Search size={18} aria-hidden="true" />
          <span className="sr-only">Search inspections</span>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="CH-2, PO-4473, L3-PR-02, ATC-0910" />
        </label>
        <div className="chips" role="group" aria-label="Filter by verdict">
          {FILTERS.map((f) => (
            <button key={f} type="button" className={`chip${filter === f ? " is-on" : ""}`} aria-pressed={filter === f} onClick={() => setFilter(f)}>
              {f === "ALL" ? "All" : f}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="app__error" role="alert">{error}</p>}
      {!checks && !error && <PlumbLoader small />}
      {checks && checks.length === 0 && <p className="hint">No inspections yet. Run one from Inspect and it will appear here.</p>}
      {checks && checks.length > 0 && shown.length === 0 && <p className="hint">No inspections match. Clear the search or pick another verdict.</p>}

      <ul className="hist">
        {shown.map((c) => {
          const isOpen = expanded === c.check_id;
          return (
            <li key={c.check_id} className="hist__item surface">
              <button type="button" className="hist__row" aria-expanded={isOpen} onClick={() => setExpanded(isOpen ? null : c.check_id)}>
                <StatusBadge status={c.worst} reason />
                <span className="hist__main">
                  <strong>{c.verdicts.map((v) => v.tag ?? v.po_ref).filter(Boolean).slice(0, 3).join(", ") || (c.verdicts.length ? "Unidentified item" : "No items")}</strong>
                  <span className="hist__sub">{c.verdicts.length} item{c.verdicts.length === 1 ? "" : "s"}{c.room_id ? ` in ${c.room_id}` : ""}</span>
                </span>
                <span className="hist__when mono">{when(c.at)}</span>
                <ChevronDown className="hist__chev" size={18} aria-hidden="true" />
              </button>
              {isOpen && (
                <ol className="stack hist__body">
                  {c.verdicts.map((v, i) => <li key={i}><Tag v={v} compact onOpen={() => setOpen({ v, c })} /></li>)}
                </ol>
              )}
            </li>
          );
        })}
      </ul>

      <AnimatePresence>
        {open && (
          <EvidenceSheet v={open.v} photos={{}} onClose={() => setOpen(null)}
            drafts={open.c.actions.filter((a) => a.title.includes(open.v.tag ?? open.v.po_ref ?? "\u0000"))} />
        )}
      </AnimatePresence>
    </div>
  );
}
