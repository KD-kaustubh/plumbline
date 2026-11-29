import type { Code } from "../api";
import { STATUS } from "../Tag";
import "../tag.css";

/** Compact verdict for lists: icon + PASS/HOLD/REVIEW (+ reason). Never colour alone. */
export function StatusBadge({ status, reason = false }: { status: Code | null; reason?: boolean }) {
  if (!status) return <span className="badge badge--none">No items</span>;
  const s = STATUS[status];
  const Icon = s.icon;
  return (
    <span className={`badge badge--${s.tone}`}>
      <Icon size={16} aria-hidden="true" strokeWidth={2.4} />
      {s.family}
      {reason && s.family !== "PASS" && <span className="badge__reason">{s.reason}</span>}
    </span>
  );
}
