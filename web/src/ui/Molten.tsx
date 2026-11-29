import { motion, useMotionValue, useReducedMotion, useSpring } from "motion/react";
import { useEffect } from "react";
import "./molten.css";

/* The ground behind the glass: slow blobs in site colours (hi-vis amber, safety orange, steel teal).
   One follows the pointer. Only transform and opacity animate. Also feeds --mx/--my for the glass light. */
const BLOBS = [
  { c: "var(--blob-amber)", s: 62, x: [-12, 8, -12], y: [-10, 6, -10], d: 26, at: ["8%", "6%"] },
  { c: "var(--blob-teal)", s: 58, x: [10, -8, 10], y: [8, -6, 8], d: 30, at: ["58%", "52%"] },
  { c: "var(--blob-haze)", s: 70, x: [6, -10, 6], y: [-8, 10, -8], d: 22, at: ["62%", "-12%"] },
];

export function Molten() {
  const still = useReducedMotion();
  const px = useMotionValue(0), py = useMotionValue(0);
  const x = useSpring(px, { stiffness: 30, damping: 20 }), y = useSpring(py, { stiffness: 30, damping: 20 });

  useEffect(() => {
    let raf = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        document.documentElement.style.setProperty("--mx", `${e.clientX}px`);
        document.documentElement.style.setProperty("--my", `${e.clientY}px`);
        if (!still) { px.set(e.clientX - innerWidth / 2); py.set(e.clientY - innerHeight / 2); }
      });
    };
    window.addEventListener("pointermove", move, { passive: true });
    return () => { window.removeEventListener("pointermove", move); cancelAnimationFrame(raf); };
  }, [still, px, py]);

  return (
    <div className="molten" aria-hidden="true">
      {BLOBS.map((b, i) => (
        <motion.span key={i} className="molten__blob"
          style={{ width: `${b.s}vmax`, height: `${b.s}vmax`, left: b.at[0], top: b.at[1], background: `radial-gradient(circle, ${b.c} 0%, transparent 66%)` }}
          animate={still ? undefined : { x: b.x.map((v) => `${v}vmax`), y: b.y.map((v) => `${v}vmax`), scale: [1, 1.08, 1] }}
          transition={{ duration: b.d, repeat: Infinity, ease: "easeInOut" }} />
      ))}
      {/* the orange blob drifts toward the pointer */}
      <motion.span className="molten__blob molten__blob--follow"
        style={{ x, y, width: "46vmax", height: "46vmax", background: "radial-gradient(circle, var(--blob-orange) 0%, transparent 64%)" }} />
      <span className="molten__grain" />
    </div>
  );
}
