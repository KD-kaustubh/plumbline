import { Loader2, RotateCcw } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useCallback, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { check, photoRef, shrink, type CheckResult, type ItemVerdict } from "../api";
import { STATUS, Tag } from "../Tag";
import { PlumbLoader } from "../ui/PlumbLoader";
import { StatusBadge } from "../ui/StatusBadge";
import { UploadZone } from "../ui/UploadZone";
import { EvidenceSheet } from "./EvidenceSheet";
import type { ShellContext } from "./Shell";

type Photo = { data: string; media_type: string; url: string };
const MAX = 6;

/** New inspection: form, then processing (plumb bob), then results, as phases of one screen. */
export function Check() {
  const { project } = useOutletContext<ShellContext>();
  const [room, setRoom] = useState("");
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<CheckResult | null>(null);
  const [byRef, setByRef] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<ItemVerdict | null>(null);
  const [settling, setSettling] = useState(false);
  const still = useReducedMotion();

  const add = useCallback(async (files: File[]) => {
    if (!files.length) return;
    const next = await Promise.all(files.slice(0, Math.max(0, MAX - photos.length)).map(shrink));
    setPhotos((p) => [...p, ...next].slice(0, MAX));
    setResult(null);
    setError("");
  }, [photos.length]);

  async function run() {
    setBusy(true);
    setError("");
    try {
      const refs = await Promise.all(photos.map((p) => photoRef(p.data)));
      const r = await check(photos.map(({ data, media_type }) => ({ data, media_type })), room || null);
      setByRef(Object.fromEntries(refs.map((ref, i) => [ref, photos[i].url]).filter(([ref]) => ref)));
      setSettling(true);
      setTimeout(() => setSettling(false), 650); // the bob hangs true for a moment before the tags drop in
      setResult(r);
      if (r.room_id && !room) setRoom(r.room_id); // a room sign sets the room for the next photos too
      setPhotos([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The check failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const phase = busy || settling ? "processing" : result ? "results" : "form";
  const count = (f: string) => result?.verdicts.filter((v) => STATUS[v.status].family === f).length ?? 0;
  const draftsFor = (v: ItemVerdict) => (result?.actions ?? []).filter((a) => a.title.includes(v.tag ?? v.po_ref ?? "\u0000"));
  const fade = still ? {} : { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0 }, transition: { duration: 0.18 } };

  return (
    <div className="check">
      <header className="page-head">
        <h1>New inspection</h1>
        <p className="page-sub">Room, photos, then check. Every answer cites the record it came from.</p>
      </header>

      <AnimatePresence mode="wait">
        {phase === "form" && (
          <motion.div key="form" className="check__form" {...fade}>
            <section className="panel surface" aria-labelledby="room-label">
              <label id="room-label" htmlFor="room" className="panel__label">Where are you?</label>
              <select id="room" value={room} onChange={(e) => setRoom(e.target.value)}>
                <option value="">Not set: read it from a room sign photo</option>
                {project?.rooms.map((r) => <option key={r.room_id} value={r.room_id}>{r.room_id}  {r.name}</option>)}
              </select>
            </section>
            <section className="panel surface" aria-label="Photos">
              <UploadZone photos={photos} max={MAX} onAdd={add} onRemove={(i) => setPhotos((ps) => ps.filter((_, j) => j !== i))} />
            </section>
            {error && <p className="app__error" role="alert">{error}</p>}
            <button className="btn btn--ink btn--big btn--wide" onClick={run} disabled={photos.length === 0}>
              {photos.length ? `Check ${photos.length} photo${photos.length === 1 ? "" : "s"}` : "Add a photo to start"}
            </button>
          </motion.div>
        )}

        {phase === "processing" && (
          <motion.section key="processing" className="processing surface" aria-label="Checking" {...fade}>
            <PlumbLoader settled={settling} />
            {photos.length > 0 && (
              <ul className="strip is-scanning">
                {photos.map((p, i) => <li key={p.url.slice(-24) + i}><img src={p.url} alt={`Photo ${i + 1} being read`} /></li>)}
              </ul>
            )}
            <p className="hint"><Loader2 className="spin" size={16} aria-hidden="true" /> Reading {photos.length || "the"} photo{photos.length === 1 ? "" : "s"} against {project ? "your records" : "the records"}</p>
          </motion.section>
        )}

        {phase === "results" && result && (
          <motion.section key="results" className="results" aria-label="Results" {...fade}>
            <div className="results__head surface">
              <h2 className="results__sum">
                {result.verdicts.length === 0
                  ? result.room_id ? `Room set to ${result.room_id}. Now photograph the equipment or packing slip.` : "No equipment found in these photos. Photograph a nameplate or packing slip."
                  : <>{result.verdicts.length} item{result.verdicts.length === 1 ? "" : "s"} checked{result.room_id ? ` in ${result.room_id}` : ""}</>}
              </h2>
              {result.verdicts.length > 0 && (
                <ul className="tally" aria-label="Verdict counts">
                  {(["HOLD", "REVIEW", "PASS"] as const).map((f) => count(f) > 0 && (
                    <li key={f}><StatusBadge status={f === "PASS" ? "MATCH" : f === "HOLD" ? "WRONG_LOCATION" : "CANNOT_MATCH"} /> <span className="mono">{count(f)}</span></li>
                  ))}
                </ul>
              )}
              <button className="btn btn--sm" onClick={() => setResult(null)}><RotateCcw size={18} aria-hidden="true" /> New inspection</button>
            </div>
            <ol className="results__list">
              {result.verdicts.map((v, i) => (
                <motion.li key={result.check_id + i} initial={still ? false : { opacity: 0, y: 12, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.22, delay: still ? 0 : i * 0.08 }}>
                  <Tag v={v} compact onOpen={() => setOpen(v)} />
                </motion.li>
              ))}
            </ol>
            <p className="results__meta mono">Read by {result.model} in {(result.latency_ms / 1000).toFixed(1)} s, ${result.cost_usd.toFixed(4)}</p>
          </motion.section>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {open && <EvidenceSheet v={open} photos={byRef} drafts={draftsFor(open)} onClose={() => setOpen(null)} />}
      </AnimatePresence>
    </div>
  );
}
