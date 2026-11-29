import { Camera, ImagePlus, Loader2, X } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { check, photoRef, shrink, type CheckResult, type ItemVerdict } from "../api";
import { Tag } from "../Tag";
import { PlumbLoader } from "../ui/PlumbLoader";
import { EvidenceSheet } from "./EvidenceSheet";
import type { ShellContext } from "./Shell";

type Photo = { data: string; media_type: string; url: string };
const MAX = 6;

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
  const camera = useRef<HTMLInputElement>(null);
  const gallery = useRef<HTMLInputElement>(null);
  const still = useReducedMotion();

  async function add(files: FileList | null) {
    if (!files) return;
    const next = await Promise.all([...files].slice(0, MAX - photos.length).map(shrink));
    setPhotos((p) => [...p, ...next]);
    setResult(null);
    setError("");
  }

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

  const step = result ? 3 : photos.length ? 2 : room ? 2 : 1;
  const flagged = result?.verdicts.filter((v) => v.status !== "MATCH").length ?? 0;
  const draftsFor = (v: ItemVerdict) => (result?.actions ?? []).filter((a) => a.title.includes(v.tag ?? v.po_ref ?? "\u0000"));

  return (
    <div className="check">
      <ol className="rail mono glass" aria-label="Steps">
        {["Room", "Photos", "Check"].map((s, i) => (
          <li key={s} className={i + 1 === step ? "is-on" : i + 1 < step ? "is-done" : ""} aria-current={i + 1 === step ? "step" : undefined}>
            <span>{i + 1}</span>{s}
          </li>
        ))}
      </ol>

      <section className="panel glass" aria-labelledby="room-label">
        <label id="room-label" htmlFor="room" className="panel__label">Where are you?</label>
        <select id="room" value={room} onChange={(e) => setRoom(e.target.value)}>
          <option value="">Not set: read it from a room sign photo</option>
          {project?.rooms.map((r) => <option key={r.room_id} value={r.room_id}>{r.room_id}  {r.name}</option>)}
        </select>
      </section>

      <section className="panel glass" aria-label="Photos">
        <span className="panel__label">What are you looking at?</span>
        <div className="shoot">
          <button className="btn btn--primary btn--big" onClick={() => camera.current?.click()} disabled={photos.length >= MAX}>
            <Camera size={26} aria-hidden="true" /> Take photo
          </button>
          <button className="btn" onClick={() => gallery.current?.click()} disabled={photos.length >= MAX}>
            <ImagePlus size={20} aria-hidden="true" /> Choose from gallery
          </button>
        </div>
        <input ref={camera} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
        <input ref={gallery} type="file" accept="image/*" multiple hidden onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
        {photos.length > 0 && (
          <ul className={busy ? "strip is-scanning" : "strip"}>
            {photos.map((p, i) => (
              <li key={p.url.slice(-24) + i}>
                <img src={p.url} alt={`Photo ${i + 1}`} />
                <button className="strip__x" aria-label={`Remove photo ${i + 1}`} onClick={() => setPhotos((ps) => ps.filter((_, j) => j !== i))}>
                  <X size={18} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="hint">Nameplates, packing slips and room signs. Up to {MAX} photos per check.</p>
      </section>

      <button className="btn btn--ink btn--big btn--wide" onClick={run} disabled={busy || photos.length === 0}>
        {busy ? <><Loader2 className="spin" size={22} aria-hidden="true" /> Checking</> : `Check ${photos.length || ""} photo${photos.length === 1 ? "" : "s"}`}
      </button>
      {(busy || settling) && <div ref={(el) => el?.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" })}><PlumbLoader settled={settling} /></div>}
      {error && <p className="app__error" role="alert">{error}</p>}

      <div aria-live="polite">
        {result && !settling && (
          <section className="results" aria-label="Results">
            <h2 className="results__sum">
              {result.verdicts.length === 0
                ? result.room_id ? `Room set to ${result.room_id}. Now photograph the equipment or packing slip.` : "No equipment found in these photos. Photograph a nameplate or packing slip."
                : <>{result.verdicts.length} item{result.verdicts.length === 1 ? "" : "s"} checked{result.room_id ? ` in ${result.room_id}` : ""}. {flagged ? `${flagged} need${flagged === 1 ? "s" : ""} action.` : "All clear."}</>}
            </h2>
            <ol className="results__list">
              <AnimatePresence>
                {result.verdicts.map((v, i) => (
                  <motion.li key={result.check_id + i} initial={still ? false : { opacity: 0, y: 12, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
                    transition={{ duration: 0.22, delay: still ? 0 : i * 0.08 }}>
                    <Tag v={v} compact onOpen={() => setOpen(v)} />
                  </motion.li>
                ))}
              </AnimatePresence>
            </ol>
            <p className="results__meta mono">Read by {result.model} in {(result.latency_ms / 1000).toFixed(1)} s, ${result.cost_usd.toFixed(4)}</p>
          </section>
        )}
      </div>

      <AnimatePresence>
        {open && <EvidenceSheet v={open} photos={byRef} drafts={draftsFor(open)} onClose={() => setOpen(null)} />}
      </AnimatePresence>
    </div>
  );
}
