import { Check, Copy, X } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import type { ActionDraft, ItemVerdict } from "../api";
import { cleanRef, SOURCE, STATUS } from "../Tag";

/** Bottom sheet: the photo with the model's read box, every source, and the drafts for this item. */
export function EvidenceSheet({ v, photos, drafts, onClose }: {
  v: ItemVerdict; photos: Record<string, string>; drafts: ActionDraft[]; onClose: () => void;
}) {
  const still = useReducedMotion();
  const close = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const done = useRef(onClose);
  done.current = onClose;
  const [copied, setCopied] = useState(-1);
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    const scroll = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // the page behind stays put
    close.current?.focus();
    const keys = (e: KeyboardEvent) => {
      if (e.key === "Escape") return done.current();
      if (e.key !== "Tab" || !dialog.current) return;
      // keep Tab inside the sheet
      const f = [...dialog.current.querySelectorAll<HTMLElement>("button, [href], [tabindex]:not([tabindex='-1'])")];
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    window.addEventListener("keydown", keys);
    return () => { window.removeEventListener("keydown", keys); document.body.style.overflow = scroll; opener?.focus(); };
  }, []); // once per opening: re-running would steal focus and lose the opener

  const evidence = v.findings.flatMap((f) => f.evidence);
  const shot = evidence.find((e) => e.source === "photo");
  const ref = shot && cleanRef(shot.ref);
  const box = shot?.ref.match(/bbox\[([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)\]/)?.slice(1).map(Number);
  const url = ref ? photos[ref] : undefined;
  const s = STATUS[v.status];

  async function copy(i: number, a: ActionDraft) {
    await navigator.clipboard?.writeText(`${a.title}\n\n${a.body}\n\nSources: ${a.refs.join(", ")}`);
    setCopied(i);
    setTimeout(() => setCopied(-1), 1600);
  }

  return (
    <div className="sheet-wrap" onClick={onClose}>
      <motion.div ref={dialog} role="dialog" aria-modal="true" aria-labelledby="sheet-title" className="sheet glass"
        initial={still ? false : { y: "100%" }} animate={{ y: 0 }} transition={{ type: "spring", stiffness: 420, damping: 40 }}
        onClick={(e) => e.stopPropagation()}>
        <div className="sheet__head">
          <h2 id="sheet-title">{s.word}{v.tag ? ` ${v.tag}` : ""}</h2>
          <button ref={close} className="icon-btn" onClick={onClose} aria-label="Close evidence"><X size={22} aria-hidden="true" /></button>
        </div>
        {url && (
          <figure className="shot">
            <img src={url} alt={`Photo that was read for ${v.tag ?? "this item"}`} />
            {box && <span className="shot__box" style={{ left: `${box[0] * 100}%`, top: `${box[1] * 100}%`, width: `${(box[2] - box[0]) * 100}%`, height: `${(box[3] - box[1]) * 100}%` }} />}
          </figure>
        )}
        {v.findings.map((f, i) => <p key={i} className="sheet__msg">{f.message}</p>)}
        <h3 className="sheet__h">Sources</h3>
        <ul className="sources">
          {evidence.map((e, i) => {
            const S = SOURCE[e.source];
            return (
              <li key={i}>
                <S.icon size={20} aria-hidden="true" />
                <div><span className="sources__k">{S.label}</span><code>{cleanRef(e.ref)}</code><span className="sources__d">{e.detail}</span></div>
              </li>
            );
          })}
        </ul>
        <p className="sheet__conf mono">{v.needs_human ? "Needs a person" : `Confidence ${Math.round(v.confidence * 100)}%`}</p>
        {!v.needs_human && v.extraction_confidence != null && v.match_score != null && (
          <p className="sheet__note">
            Reading {Math.round(v.extraction_confidence * 100)}% (the model's own estimate) × record match {Math.round(v.match_score * 100)}%.
            Not a calibrated probability; below 75% the item goes to a person.
          </p>
        )}
        {drafts.length > 0 && <h3 className="sheet__h">Drafts to approve</h3>}
        {drafts.map((a, i) => (
          <div key={i} className="draft">
            <p className="draft__title">{a.title}</p>
            <p className="draft__body">{a.body}</p>
            <button className="btn btn--sm" onClick={() => copy(i, a)}>
              {copied === i ? <><Check size={18} aria-hidden="true" /> Copied</> : <><Copy size={18} aria-hidden="true" /> Copy draft</>}
            </button>
          </div>
        ))}
      </motion.div>
    </div>
  );
}
