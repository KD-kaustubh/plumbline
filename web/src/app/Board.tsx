import { RefreshCw } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import { getFlags, getLedger, type ItemVerdict, type LedgerLine } from "../api";
import { Tag } from "../Tag";
import { PlumbLoader } from "../ui/PlumbLoader";

export function Board() {
  const [flags, setFlags] = useState<ItemVerdict[] | null>(null);
  const [lines, setLines] = useState<LedgerLine[] | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const still = useReducedMotion();

  const load = useCallback(() => {
    setError("");
    setLoading(true);
    Promise.all([getFlags(), getLedger()]).then(([f, l]) => { setFlags(f); setLines(l); })
      .catch(() => setError("Could not load the site board. Check the connection and refresh."))
      .finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const pos = lines ? [...new Set(lines.map((l) => l.po_ref.split("#")[0]))] : [];
  const touched = lines?.filter((l) => l.received > 0).length ?? 0;

  return (
    <div className="board">
      <div className="board__head">
        <h1>Site board</h1>
        <button className="btn btn--sm" onClick={load}><RefreshCw size={18} aria-hidden="true" /> Refresh</button>
      </div>
      {loading && <PlumbLoader small />}
      {error && <p className="app__error" role="alert">{error}</p>}

      <section aria-labelledby="flags-h">
        <h2 id="flags-h" className="board__h">Open flags {flags && <span className="count mono">{flags.length}</span>}</h2>
        {flags && flags.length === 0 && <p className="hint">No open flags. Every item checked so far is OK.</p>}
        <ul className="flags">
          {flags?.map((v, i) => <li key={i}><Tag v={v} compact /></li>)}
        </ul>
      </section>

      <section aria-labelledby="del-h">
        <h2 id="del-h" className="board__h">Deliveries against orders</h2>
        <p className="hint">{touched} of {lines?.length ?? 0} order lines have deliveries logged.</p>
        {pos.map((po) => (
          <div key={po} className="po glass">
            <h3 className="po__id mono">{po}</h3>
            <ul className="po__lines">
              {lines!.filter((l) => l.po_ref.startsWith(po + "#")).map((l) => {
                const pct = Math.min(100, (l.received / l.ordered) * 100);
                return (
                  <li key={l.po_ref}>
                    <div className="po__row">
                      <span><code>{l.po_ref.split("#")[1]}</code> {l.description}</span>
                      <span className={`mono po__n po__n--${l.received === 0 ? "none" : l.status.toLowerCase()}`}>{l.received}/{l.ordered}</span>
                    </div>
                    <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={l.ordered} aria-valuenow={l.received} aria-label={`${l.po_ref} received`}>
                      <motion.span initial={still ? false : { scaleX: 0 }} animate={{ scaleX: pct / 100 }} transition={{ duration: 0.5 }}
                        className={l.status === "OVER" ? "bar__fill bar__fill--over" : "bar__fill"} />
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </section>
    </div>
  );
}
