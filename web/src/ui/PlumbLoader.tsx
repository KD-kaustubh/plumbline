import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import "./plumb.css";

const STAGES = ["Reading the photo", "Matching your orders", "Checking drawings and submittals", "Writing the verdict"];

/** A plumb bob swinging on its line while a check runs; when `settled`, it hangs true and says so. */
export function PlumbLoader({ settled = false, small = false }: { settled?: boolean; small?: boolean }) {
  const still = useReducedMotion();
  const [i, setI] = useState(0);
  useEffect(() => {
    if (settled) return;
    const t = setInterval(() => setI((n) => Math.min(n + 1, STAGES.length - 1)), 1800);
    return () => clearInterval(t);
  }, [settled]);

  const swing = settled || still
    ? { rotate: 0 }
    : { rotate: [-18, 15, -11, 8, -5, 3, -1.5, 0, -18] };

  return (
    <div className={`plumb glass${small ? " plumb--small" : ""}${settled ? " is-settled" : ""}`} role="status" aria-live="polite">
      <svg viewBox="0 0 60 90" className="plumb__svg" aria-hidden="true">
        <line x1="10" y1="4" x2="50" y2="4" className="plumb__beam" />
        <motion.g style={{ originX: "30px", originY: "4px" }} animate={swing}
          transition={settled || still ? { type: "spring", stiffness: 420, damping: 14 } : { duration: 3.2, repeat: Infinity, ease: "easeInOut" }}>
          <line x1="30" y1="4" x2="30" y2="58" className="plumb__line" />
          <path d="M22 58h16l-8 26z" className="plumb__bob" />
        </motion.g>
        {settled && <motion.path d="M18 76 l8 8 l16 -18" className="plumb__tick" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.3 }} />}
      </svg>
      <div className="plumb__text">
        <strong>{settled ? "Plumb. Results below." : STAGES[i]}</strong>
        {!small && !settled && <span className="plumb__steps mono">{i + 1} / {STAGES.length}</span>}
      </div>
    </div>
  );
}
