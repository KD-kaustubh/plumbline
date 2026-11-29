import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import "./molten.css";

/* The ambient ground behind the glass chrome: two soft blobs in site colours (hi-vis amber, steel teal).
   Desktop: a 60 s drift. Phones (coarse pointer), reduced motion and hidden tabs: still. */
const BLOBS = [
  { c: "var(--blob-amber)", s: 64, at: ["-6%", "-10%"], x: [0, 6, 0], y: [0, 4, 0] },
  { c: "var(--blob-teal)", s: 60, at: ["56%", "48%"], x: [0, -6, 0], y: [0, -4, 0] },
];

function useMoves() {
  const still = useReducedMotion();
  const [visible, setVisible] = useState(() => !document.hidden);
  const coarse = typeof matchMedia !== "undefined" && matchMedia("(pointer: coarse)").matches;
  useEffect(() => {
    const on = () => setVisible(!document.hidden);
    document.addEventListener("visibilitychange", on);
    return () => document.removeEventListener("visibilitychange", on);
  }, []);
  return !still && !coarse && visible;
}

export function Molten() {
  const moves = useMoves();
  return (
    <div className="molten" aria-hidden="true">
      {BLOBS.map((b, i) => (
        <motion.span key={i} className="molten__blob"
          style={{ width: `${b.s}vmax`, height: `${b.s}vmax`, left: b.at[0], top: b.at[1], background: `radial-gradient(circle, ${b.c} 0%, transparent 66%)` }}
          animate={moves ? { x: b.x.map((v) => `${v}vmax`), y: b.y.map((v) => `${v}vmax`) } : { x: 0, y: 0 }}
          transition={moves ? { duration: 60, repeat: Infinity, ease: "easeInOut" } : { duration: 0 }} />
      ))}
      <span className="molten__grain" />
    </div>
  );
}
