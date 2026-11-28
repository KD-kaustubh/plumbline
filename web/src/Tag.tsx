import {
  BookOpen, Camera, CircleCheck, CircleHelp, ClipboardList, FileCheck, MapPinOff, OctagonAlert, PackageMinus, PackagePlus, Receipt, Ruler, type LucideIcon,
} from "lucide-react";
import type { Code, ItemVerdict, Source } from "./api";

const STATUS: Record<Code, { word: string; icon: LucideIcon; tone: "ok" | "stop" | "hold" | "ask" }> = {
  MATCH: { word: "OK", icon: CircleCheck, tone: "ok" },
  WRONG_LOCATION: { word: "HOLD: WRONG ROOM", icon: MapPinOff, tone: "stop" },
  NOT_APPROVED: { word: "HOLD: NOT APPROVED", icon: OctagonAlert, tone: "hold" },
  SPEC_DEVIATION: { word: "HOLD: OFF SPEC", icon: OctagonAlert, tone: "hold" },
  SHORT: { word: "SHORT", icon: PackageMinus, tone: "hold" },
  OVER: { word: "OVER", icon: PackagePlus, tone: "stop" },
  CANNOT_MATCH: { word: "CHECK BY HAND", icon: CircleHelp, tone: "ask" },
};

const SOURCE: Record<Source, { icon: LucideIcon; label: string }> = {
  photo: { icon: Camera, label: "Photo" },
  po: { icon: Receipt, label: "Purchase order" },
  submittal: { icon: FileCheck, label: "Submittal" },
  spec: { icon: BookOpen, label: "Spec" },
  drawing: { icon: Ruler, label: "Drawing" },
  ledger: { icon: ClipboardList, label: "Delivery log" },
};

export function Tag({ v }: { v: ItemVerdict }) {
  const s = STATUS[v.status];
  const Icon = s.icon;
  const evidence = v.findings.flatMap((f) => f.evidence);
  const seen = new Set<string>();
  return (
    <article className={`tag tag--${s.tone}`} aria-label={`${s.word}${v.tag ? ` for ${v.tag}` : ""}`}>
      <span className="tag__hole" aria-hidden="true" />
      <header className="tag__head">
        <Icon className="tag__icon" aria-hidden="true" size={28} strokeWidth={2.25} />
        <h3 className="tag__word">{s.word}</h3>
      </header>
      {(v.tag || v.po_ref) && (
        <p className="tag__codes">
          {v.tag && <code>{v.tag}</code>}
          {v.po_ref && <code>{v.po_ref}</code>}
        </p>
      )}
      {v.findings.map((f, i) => (
        <p key={i} className="tag__msg">{f.message}</p>
      ))}
      <ul className="tag__evidence" aria-label="Where this came from">
        {evidence.map((e) => {
          const key = `${e.source}:${e.ref}`;
          if (seen.has(key)) return null;
          seen.add(key);
          const S = SOURCE[e.source];
          return (
            <li key={key}>
              <S.icon size={18} aria-hidden="true" />
              <span className="sr-only">{S.label}: </span>
              <code>{e.ref.replace(/ bbox\[.*\]$/, "")}</code>
              <span className="tag__detail">{e.detail}</span>
            </li>
          );
        })}
      </ul>
      <p className="tag__conf">
        {v.needs_human ? "A person needs to check this." : `Confidence ${Math.round(v.confidence * 100)}%`}
      </p>
    </article>
  );
}
