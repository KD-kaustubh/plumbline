import { Camera, Check, Copy, ImagePlus, Loader2, X } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { check, getProject, shrink, type CheckResult, type Project } from "./api";
import { Tag } from "./Tag";

type Photo = { data: string; media_type: string; url: string };

export function App() {
  const [project, setProject] = useState<Project | null>(null);
  const [room, setRoom] = useState("");
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<CheckResult | null>(null);
  const [copied, setCopied] = useState(-1);
  const camera = useRef<HTMLInputElement>(null);
  const gallery = useRef<HTMLInputElement>(null);
  const still = useReducedMotion();

  useEffect(() => {
    getProject().then(setProject).catch(() => setError("No connection to the checker. Check the laptop running Plumbline is on the same Wi-Fi."));
  }, []);

  async function add(files: FileList | null) {
    if (!files) return;
    const room_left = 6 - photos.length;
    const next = await Promise.all([...files].slice(0, room_left).map(shrink));
    setPhotos((p) => [...p, ...next]);
    setResult(null);
  }

  async function run() {
    setBusy(true);
    setError("");
    try {
      const r = await check(photos.map(({ data, media_type }) => ({ data, media_type })), room || null);
      setResult(r);
      if (r.room_id && !room) setRoom(r.room_id); // a room sign sets the room for the next photos too
      setPhotos([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The check failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function copy(i: number, text: string) {
    await navigator.clipboard?.writeText(text);
    setCopied(i);
    setTimeout(() => setCopied(-1), 1600);
  }

  const flagged = result?.verdicts.filter((v) => v.status !== "MATCH").length ?? 0;

  return (
    <main className="page">
      <header className="top">
        <h1 className="brand">Plumbline</h1>
        {project && <p className="project">{project.name.replace("project_", "Project ").replace(/\b\w/g, (c) => c.toUpperCase())}</p>}
      </header>

      <section className="step" aria-labelledby="room-label">
        <label id="room-label" htmlFor="room">Room</label>
        <select id="room" value={room} onChange={(e) => setRoom(e.target.value)}>
          <option value="">Not set: read it from a room sign photo</option>
          {project?.rooms.map((r) => (
            <option key={r.room_id} value={r.room_id}>{r.room_id}  {r.name}</option>
          ))}
        </select>
      </section>

      <section className="step" aria-label="Photos">
        <button className="btn btn--hivis" onClick={() => camera.current?.click()} disabled={photos.length >= 6}>
          <Camera size={26} aria-hidden="true" /> Take photo
        </button>
        <button className="btn btn--quiet" onClick={() => gallery.current?.click()} disabled={photos.length >= 6}>
          <ImagePlus size={20} aria-hidden="true" /> Choose from gallery
        </button>
        <input ref={camera} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
        <input ref={gallery} type="file" accept="image/*" multiple hidden onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
        {photos.length > 0 && (
          <ul className="thumbs">
            {photos.map((p, i) => (
              <li key={p.url.slice(-24) + i}>
                <img src={p.url} alt={`Photo ${i + 1}`} />
                <button className="thumb-x" aria-label={`Remove photo ${i + 1}`} onClick={() => setPhotos((ps) => ps.filter((_, j) => j !== i))}>
                  <X size={18} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="hint">Nameplates, packing slips and room signs. Up to 6 photos per check.</p>
      </section>

      <button className="btn btn--ink" onClick={run} disabled={busy || photos.length === 0}>
        {busy ? <><Loader2 className="spin" size={22} aria-hidden="true" /> Checking</> : <>Check {photos.length || ""} photo{photos.length === 1 ? "" : "s"}</>}
      </button>

      {error && <p className="error" role="alert">{error}</p>}

      <div aria-live="polite">
        {result && (
          <section className="results" aria-label="Results">
            <h2 className="summary">
              {result.verdicts.length === 0
                ? result.room_id
                  ? `Room set to ${result.room_id}. Now photograph the equipment or packing slip.`
                  : "No equipment found in these photos. Photograph a nameplate or packing slip."
                : <>
                    {result.verdicts.length} item{result.verdicts.length === 1 ? "" : "s"} checked{result.room_id ? ` in ${result.room_id}` : ""}.{" "}
                    {flagged ? `${flagged} need${flagged === 1 ? "s" : ""} action.` : "All clear."}
                  </>}
            </h2>
            <ol className="tags">
              <AnimatePresence>
                {result.verdicts.map((v, i) => (
                  <motion.li key={result.check_id + i} initial={still ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.2, delay: still ? 0 : i * 0.06 }}>
                    <Tag v={v} />
                  </motion.li>
                ))}
              </AnimatePresence>
            </ol>
            {result.actions.length > 0 && (
              <>
                <h2 className="drafts-title">Drafts to approve</h2>
                <ul className="drafts">
                  {result.actions.map((a, i) => (
                    <li key={i} className="draft">
                      <p className="draft__title">{a.title}</p>
                      <p className="draft__body">{a.body}</p>
                      <button className="btn btn--quiet btn--small" onClick={() => copy(i, `${a.title}\n\n${a.body}\n\nSources: ${a.refs.join(", ")}`)}>
                        {copied === i ? <><Check size={18} aria-hidden="true" /> Copied</> : <><Copy size={18} aria-hidden="true" /> Copy</>}
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            )}
            <p className="meta">Read by {result.model} in {(result.latency_ms / 1000).toFixed(1)} s, cost ${result.cost_usd.toFixed(4)}.</p>
          </section>
        )}
      </div>
    </main>
  );
}
