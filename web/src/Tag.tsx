import {
  BookOpen, Camera, CircleCheck, CircleHelp, ClipboardList, FileCheck, MapPinOff, OctagonAlert, PackageMinus, PackagePlus, Receipt, Ruler, type LucideIcon,
} from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import type { Code, ItemVerdict, Source } from "./api";
import "./tag.css";

/* Three answers a site lead needs first (PASS / HOLD / REVIEW), then the reason. Display only: backend codes are unchanged. */
export type Family = "PASS" | "HOLD" | "REVIEW";
const entry = (family: Family, reason: string, icon: LucideIcon) => ({
  family, reason, icon, tone: (family === "PASS" ? "ok" : family === "HOLD" ? "red" : "ask") as "ok" | "red" | "ask",
  word: family === "PASS" ? "PASS" : `${family}: ${reason}`,
});
export const STATUS: Record<Code, ReturnType<typeof entry>> = {
  MATCH: entry("PASS", "Matches the order, drawing and spec", CircleCheck),
  WRONG_LOCATION: entry("HOLD", "Wrong room", MapPinOff),
  NOT_APPROVED: entry("HOLD", "Not approved", OctagonAlert),
  SPEC_DEVIATION: entry("HOLD", "Off spec", OctagonAlert),
  SHORT: entry("HOLD", "Short delivery", PackageMinus),
  OVER: entry("HOLD", "Over delivery", PackagePlus),
  CANNOT_MATCH: entry("REVIEW", "Check by hand", CircleHelp),
};

export const SOURCE: Record<Source, { icon: LucideIcon; label: string }> = {
  photo: { icon: Camera, label: "Photo" },
  po: { icon: Receipt, label: "Purchase order" },
  submittal: { icon: FileCheck, label: "Submittal" },
  spec: { icon: BookOpen, label: "Spec" },
  drawing: { icon: Ruler, label: "Drawing" },
  ledger: { icon: ClipboardList, label: "Delivery log" },
};

export const cleanRef = (ref: string) => ref.replace(/ bbox\[.*\]$/, "");

export function Tag({ v, compact = false, onOpen }: { v: ItemVerdict; compact?: boolean; onOpen?: () => void }) {
  const s = STATUS[v.status];
  const Icon = s.icon;
  const still = useReducedMotion();
  const seen = new Set<string>();
  const evidence = v.findings.flatMap((f) => f.evidence).filter((e) => {
    const k = `${e.source}:${e.ref}`;
    return seen.has(k) ? false : (seen.add(k), true);
  });
  const body = (
    <>
      <span className="tag__hole" aria-hidden="true" />
      <div className="tag__head">
        <Icon className="tag__icon" aria-hidden="true" size={26} strokeWidth={2.25} />
        <h3 className="tag__word">
          {s.family}
          {s.tone === "red" && (
            <svg className="tag__ring" viewBox="0 0 200 14" preserveAspectRatio="none" aria-hidden="true">
              <motion.path d="M2 9 C 40 3, 80 13, 120 7 S 180 4, 198 9"
                initial={{ pathLength: still ? 1 : 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.6, delay: 0.15 }} />
            </svg>
          )}
        </h3>
        <span className="tag__reason">{s.reason}</span>
      </div>
      {(v.tag || v.po_ref) && (
        <p className="tag__codes mono">{v.tag && <span>{v.tag}</span>}{v.po_ref && <span>{v.po_ref}</span>}</p>
      )}
      {v.findings.map((f, i) => <p key={i} className="tag__msg">{f.message}</p>)}
      {!compact && (
        <ul className="tag__evidence" aria-label="Where this came from">
          {evidence.map((e) => {
            const S = SOURCE[e.source];
            return (
              <li key={`${e.source}:${e.ref}`}>
                <S.icon size={18} aria-hidden="true" />
                <span className="sr-only">{S.label}: </span>
                <code>{cleanRef(e.ref)}</code>
                <span className="tag__detail">{e.detail}</span>
              </li>
            );
          })}
        </ul>
      )}
      <p className="tag__conf">
        {v.needs_human ? "A person needs to check this." : `Confidence ${Math.round(v.confidence * 100)}%`}
        {onOpen && <span className="tag__more"> Show evidence</span>}
      </p>
    </>
  );
  const cls = `tag tag--${s.tone}${compact ? " tag--compact" : ""}`;
  return onOpen
    ? <button type="button" className={cls} onClick={onOpen} aria-label={`${s.word}${v.tag ? ` for ${v.tag}` : ""}. Show evidence`}>{body}</button>
    : <article className={cls} aria-label={`${s.word}${v.tag ? ` for ${v.tag}` : ""}`}>{body}</article>;
}
