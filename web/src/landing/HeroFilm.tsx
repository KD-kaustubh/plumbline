import { Pause, Play } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

/* One check, start to finish: photo, read, link, compare with the drawing, red-line, hold tag. */
const STEPS = ["Photo", "Read", "Link", "Compare", "Mark up", "Hold"] as const;
const LAST = STEPS.length - 1;
const STEP_MS = 1700;

const draw = (on: boolean, delay = 0) => ({
  initial: { pathLength: 0, opacity: 0 },
  animate: on ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0 },
  transition: { duration: on ? 0.9 : 0.2, delay: on ? delay : 0, ease: "easeInOut" as const },
});
const show = (on: boolean, delay = 0) => ({
  initial: { opacity: 0 },
  animate: { opacity: on ? 1 : 0 },
  transition: { duration: 0.35, delay: on ? delay : 0 },
});

export function HeroFilm() {
  const still = useReducedMotion();
  const [step, setStep] = useState(still ? LAST : 0);
  const [playing, setPlaying] = useState(!still);

  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(() => setStep((s) => (s >= LAST + 1 ? 0 : s + 1)), step === LAST ? STEP_MS * 2 : STEP_MS);
    return () => clearTimeout(t);
  }, [step, playing]);

  const at = (n: number) => Math.min(step, LAST) >= n;

  return (
    <figure className="film glass" aria-label="Plumbline checking a chiller nameplate against the drawings and flagging it in the wrong room">
      <div className="film__bar">
        <ol className="film__steps" aria-hidden="true">
          {STEPS.map((s, i) => (
            <li key={s} className={i === Math.min(step, LAST) ? "is-on" : i < step ? "is-done" : ""}>{s}</li>
          ))}
        </ol>
        <button className="film__toggle" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause the animation" : "Play the animation"}>
          {playing ? <Pause size={18} aria-hidden="true" /> : <Play size={18} aria-hidden="true" />}
        </button>
      </div>
      <svg viewBox="0 0 900 560" className="film__svg sheet-grid" role="img" aria-hidden="true">
        {/* phone with the nameplate photo */}
        <g>
          <rect x="24" y="20" width="250" height="520" rx="34" className="f-phone" />
          <rect x="40" y="70" width="218" height="400" rx="6" className="f-photo" />
          <g className="f-plate">
            <rect x="56" y="150" width="186" height="230" rx="6" />
            <text x="72" y="185" className="f-t f-t--b">ARCTON THERMAL</text>
            <text x="72" y="222" className="f-t f-t--s">MODEL NO.</text>
            <text x="72" y="248" className="f-t f-t--m">ATC-0910-W</text>
            <text x="72" y="282" className="f-t f-t--s">CAPACITY</text>
            <text x="72" y="306" className="f-t f-t--m">900 TR</text>
            <rect x="160" y="330" width="70" height="36" className="f-sticker" />
            <text x="172" y="355" className="f-t f-t--tag">CH-2</text>
          </g>
          <motion.rect x="66" y="230" width="150" height="26" className="f-read" {...draw(at(1))} />
          <motion.rect x="155" y="325" width="80" height="46" className="f-read" {...draw(at(1), 0.25)} />
          <motion.g {...show(at(1), 0.4)}>
            <text x="44" y="500" className="f-t f-t--s">read: ATC-0910-W  1.00</text>
            <text x="44" y="522" className="f-t f-t--s">read: CH-2  1.00</text>
          </motion.g>
          <circle cx="149" cy="45" r="5" className="f-cam" />
        </g>

        {/* records the photo links to */}
        {[
          { y: 110, k: "PO-4471#L1", v: "Chiller 900 TR x2" },
          { y: 230, k: "M-401 schedule", v: "CH-2 in L4-PR-01" },
          { y: 350, k: "S-236416-01 r1", v: "Approved" },
        ].map((r, i) => (
          <g key={r.k}>
            <motion.path d={`M240 ${i === 2 ? 348 : 244} C 300 ${i === 2 ? 348 : 244}, 290 ${r.y + 30}, 330 ${r.y + 30}`} className="f-link" {...draw(at(2), i * 0.2)} />
            <motion.g {...show(at(2), 0.3 + i * 0.2)}>
              <rect x="330" y={r.y} width="200" height="62" rx="4" className="f-chip" />
              <text x="344" y={r.y + 26} className="f-t f-t--m">{r.k}</text>
              <text x="344" y={r.y + 50} className="f-t f-t--s">{r.v}</text>
            </motion.g>
          </g>
        ))}
        <motion.path d="M530 261 C 570 261, 560 150, 600 150" className="f-link" {...draw(at(3))} />

        {/* the drawing sheet */}
        <g>
          <rect x="580" y="20" width="300" height="520" className="f-sheet" />
          <rect x="600" y="60" width="260" height="170" className="f-room" />
          <text x="612" y="86" className="f-t f-t--s">L4-PR-01  LEVEL 4 PLANT</text>
          <rect x="600" y="270" width="260" height="170" className="f-room" />
          <text x="612" y="296" className="f-t f-t--s">L3-PR-02  LEVEL 3 PLANT</text>
          {[640, 750].map((x, i) => (
            <g key={x}>
              <motion.rect x={x} y="120" width="74" height="70" className={i === 1 ? "f-eq f-eq--hit" : "f-eq"}
                animate={{ opacity: at(3) && i === 0 ? 0.4 : 1 }} />
              <circle cx={x + 37} cy="155" r="20" className="f-eq-c" />
              <text x={x + 18} y="214" className="f-t f-t--s">CH-{i + 1}</text>
            </g>
          ))}
          {/* where the photo was taken */}
          <motion.g {...show(at(3))}>
            <circle cx="690" cy="372" r="10" className="f-here" />
            <text x="708" y="378" className="f-t f-t--s">photo here</text>
          </motion.g>
          <motion.path d="M787 192 C 790 260, 730 320, 698 358" className="f-arrow" {...draw(at(3), 0.3)} />
          {/* red-line revision cloud */}
          <motion.path
            d="M650 330 q 15 -22 35 -6 q 18 -22 40 -4 q 22 -20 42 0 q 26 -8 30 18 q 22 10 6 32 q 14 22 -12 30 q -4 26 -34 18 q -18 20 -40 4 q -22 16 -38 -4 q -26 4 -28 -22 q -22 -12 -6 -32 q -12 -24 5 -34 z"
            className="f-cloud" {...draw(at(4))} />
          <rect x="600" y="470" width="260" height="56" className="f-title" />
          <text x="612" y="494" className="f-t f-t--s">PROJECT ALPHA</text>
          <text x="612" y="516" className="f-t f-t--m">SHEET M-401</text>
        </g>

        {/* the hold tag */}
        <motion.g
          initial={{ opacity: 0, scale: 1.25, rotate: -6 }}
          animate={at(5) ? { opacity: 1, scale: 1, rotate: -4 } : { opacity: 0, scale: 1.25, rotate: -6 }}
          transition={{ type: "spring", stiffness: 380, damping: 22 }}
          style={{ originX: "760px", originY: "430px" }}>
          <rect x="640" y="392" width="236" height="96" rx="8" className="f-tag" />
          <circle cx="664" cy="416" r="8" className="f-tag-hole" />
          <text x="684" y="426" className="f-t f-t--hold">HOLD</text>
          <text x="684" y="452" className="f-t f-t--tagline">WRONG ROOM</text>
          <text x="684" y="474" className="f-t f-t--tagsub">CH-2 belongs in L4-PR-01</text>
        </motion.g>
      </svg>
    </figure>
  );
}
