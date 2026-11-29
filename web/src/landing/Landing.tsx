import { ArrowRight, GitBranch } from "lucide-react";
import { animate, motion, useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import type { ItemVerdict } from "../api";
import { Mark } from "../Mark";
import { STATUS, Tag } from "../Tag";
import { Molten } from "../ui/Molten";
import { ThemeToggle } from "../ui/ThemeToggle";
import { HeroFilm } from "./HeroFilm";
import "./landing.css";

const REPO = "https://github.com/KD-kaustubh/plumbline";

const SAMPLE: ItemVerdict = {
  tag: "CH-2", po_ref: "PO-4471#L1", status: "WRONG_LOCATION", confidence: 1, needs_human: false,
  findings: [{
    code: "WRONG_LOCATION", message: "CH-2 is in L3-PR-02; drawings place it in L4-PR-01.",
    evidence: [
      { source: "drawing", ref: "M-401 eq.schedule CH-2", detail: "CH-2 scheduled for L4-PR-01" },
      { source: "po", ref: "PO-4471#L1", detail: "Water-cooled centrifugal chiller 900 TR" },
      { source: "submittal", ref: "S-236416-01 rev 1", detail: "APPROVED model ATC-0910-W" },
      { source: "photo", ref: "IMG_7eea0183", detail: "observed in L3-PR-02" },
    ],
  }],
};

const STEPS = [
  { t: "Photograph the item", d: "Point the phone at a nameplate, a packing slip or the room sign. Up to six photos in one check." },
  { t: "Read the plate or slip", d: "The model only transcribes: model number, tag, ratings, quantities, each with a confidence and where it sits in the photo." },
  { t: "Link it to your records", d: "Plain code matches the reading to your purchase order line, the drawing schedule, the submittal log and the spec." },
  { t: "Decide one verdict", d: "Each item gets one verdict. If the reading is weak or two lines fit, it hands the item to a person." },
  { t: "Draft the next step", d: "A hold tag, a shortage claim, a back-order request or an RFI, written from the evidence and waiting for approval." },
];

const VERDICTS = [
  { c: "MATCH", w: "OK", tone: "ok", m: "Right item, right room, approved, meets spec." },
  { c: "WRONG_LOCATION", w: "WRONG ROOM", tone: "red", m: "The drawing schedules it somewhere else. Hold it." },
  { c: "NOT_APPROVED", w: "NOT APPROVED", tone: "red", m: "Latest submittal is pending, rejected or for another model." },
  { c: "SPEC_DEVIATION", w: "OFF SPEC", tone: "red", m: "A nameplate rating misses the spec or the schedule." },
  { c: "SHORT", w: "SHORT", tone: "red", m: "Received to date is below the order, summed across slips." },
  { c: "OVER", w: "OVER", tone: "red", m: "More arrived than was ordered on that line." },
  { c: "CANNOT_MATCH", w: "CHECK BY HAND", tone: "ask", m: "Unreadable, not on any order, or two lines fit. A person decides." },
] as const;

const MEASURED = [
  ["OK", 0.94, 1.0], ["NOT APPROVED", 1.0, 1.0], ["OFF SPEC", 1.0, 1.0],
  ["SHORT", 1.0, 1.0], ["CHECK BY HAND", 1.0, 1.0], ["WRONG ROOM", 1.0, 0.83],
] as const;

function Counter({ to, decimals = 0, prefix = "", suffix = "" }: { to: number; decimals?: number; prefix?: string; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { once: true });
  const still = useReducedMotion();
  const [v, setV] = useState(still ? to : 0);
  useEffect(() => {
    if (!seen || still) return;
    const c = animate(0, to, { duration: 1.2, ease: "easeOut", onUpdate: setV });
    return () => c.stop();
  }, [seen, still, to]);
  return <span ref={ref}>{prefix}{v.toFixed(decimals)}{suffix}</span>;
}

function Fragment({ i }: { i: number }) {
  if (i === 0) return <div className="stage__cam"><span className="stage__shot">ATC-0910-W<br />CH-2</span><span className="stage__btn">Take photo</span></div>;
  if (i === 1) return <dl className="stage__read mono">
    <dt>doc_type</dt><dd>nameplate</dd><dt>model</dt><dd>ATC-0910-W <em>1.00</em></dd>
    <dt>tag</dt><dd>CH-2 <em>1.00</em></dd><dt>capacity</dt><dd>900 TR <em>0.99</em></dd></dl>;
  if (i === 2) return <ul className="stage__links mono">
    <li>PO-4471#L1 <span>model match 1.00</span></li><li>M-401 schedule CH-2 <span>L4-PR-01</span></li>
    <li>S-236416-01 rev 1 <span>APPROVED</span></li><li>23 64 16 §2.3.B <span>min 900 TR</span></li></ul>;
  if (i === 3) return <Tag v={SAMPLE} compact />;
  return <div className="stage__draft"><strong>HOLD CH-2: wrong location</strong>
    <p>CH-2 is in L3-PR-02; drawings place it in L4-PR-01. Do not install. Confirm the destination on the drawing before moving it.</p>
    <span className="mono">needs approval</span></div>;
}

function Steps() {
  return (
    <ol className="steps">
      {STEPS.map((s, i) => (
        <li key={s.t} className="steps__row">
          <div className="steps__text">
            <span className="steps__n mono">{String(i + 1).padStart(2, "0")}</span>
            <h3>{s.t}</h3>
            <p>{s.d}</p>
          </div>
          <div className="steps__ui sheet-grid" data-ui aria-hidden="true"><Fragment i={i} /></div>
        </li>
      ))}
    </ol>
  );
}

function AmberDiagram() {
  const lanes = [
    { y: 60, l: "Purchase orders" }, { y: 140, l: "Drawing schedules" },
    { y: 220, l: "Submittal log" }, { y: 300, l: "Spec sections" },
  ];
  return (
    <svg viewBox="0 0 560 360" className="amber" aria-hidden="true">
      <rect x="10" y="150" width="120" height="60" rx="6" className="amber__node" />
      <text x="70" y="186" className="amber__t" textAnchor="middle">Amber</text>
      <path id="a0" d="M130 180 H 230" className="amber__line" />
      <rect x="230" y="140" width="140" height="80" rx="6" className="amber__core" />
      <text x="300" y="176" className="amber__t" textAnchor="middle">Plumbline</text>
      <text x="300" y="200" className="amber__s" textAnchor="middle">MCP server</text>
      {lanes.map((l, i) => (
        <g key={l.l}>
          <path id={`l${i}`} d={`M370 180 C 410 180, 400 ${l.y + 20}, 440 ${l.y + 20}`} className="amber__line" />
          <rect x="440" y={l.y} width="112" height="40" rx="4" className="amber__node" />
          <text x="496" y={l.y + 25} className="amber__s" textAnchor="middle">{l.l}</text>
          <circle r="4" className="amber__pulse"><animateMotion dur={`${2.6 + i * 0.3}s`} repeatCount="indefinite"><mpath href={`#l${i}`} /></animateMotion></circle>
        </g>
      ))}
      <circle r="5" className="amber__pulse"><animateMotion dur="2.8s" repeatCount="indefinite"><mpath href="#a0" /></animateMotion></circle>
    </svg>
  );
}

export function Landing() {
  useEffect(() => { document.documentElement.dataset.type = "software"; }, []);
  return (
    <>
      <Molten />
      <a className="skip" href="#main">Skip to content</a>
      <header className="nav glass">
        <div className="wrap nav__in">
          <Link to="/" className="brand"><Mark /> Plumbline</Link>
          <nav aria-label="Main">
            <a href="#how">How it works</a>
            <a href="#amber">For Amber</a>
            <a href="#results">Results</a>
            <Link className="btn btn--primary btn--sm" to="/app">Start a check</Link>
            <ThemeToggle />
          </nav>
        </div>
      </header>

      <main id="main">
        <section className="hero" data-enter>
          <div className="wrap hero__in">
            <motion.div className="hero__copy hero-text" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
              <h1>Site checks for data-centre builds: photo in, cited verdict out.</h1>
              <p className="lede">Plumbline reads a nameplate, packing slip or room sign and checks it against your purchase orders, submittals, spec and drawings. Every answer names the row it came from. When it cannot match, it says so.</p>
              <p className="fact mono glass">34 of 35 held-out checks right, at $0.0013 each</p>
              <div className="actions">
                <Link className="btn btn--primary" to="/app">Start a check <ArrowRight size={20} aria-hidden="true" /></Link>
                <a className="btn" href="#how">See it work</a>
              </div>
            </motion.div>
            <motion.div className="hero__visual" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.15 }}>
              <HeroFilm />
            </motion.div>
          </div>
        </section>

        <section className="band" id="problem">
          <div className="wrap glass">
            <h2>One unit in the wrong room costs weeks</h2>
            <p className="sub">Site teams make hundreds of small checks a day from memory and phone calls. These are the ones that slip.</p>
            <div className="cards3">
              <article className="card">
                <svg viewBox="0 0 200 110" aria-hidden="true" className="card__fig">
                  <rect x="10" y="10" width="80" height="40" className="fig-room" /><rect x="10" y="60" width="80" height="40" className="fig-room" />
                  <rect x="40" y="70" width="22" height="20" className="fig-hit" /><path d="M120 30 C 150 30, 150 80, 70 80" className="fig-arrow" />
                  <text x="120" y="24" className="fig-t">scheduled L4</text></svg>
                <h3>Right model, wrong floor</h3>
                <p>A 900 TR chiller meant for level 4 is bolted in on level 3. Nobody notices until it is commissioned.</p>
              </article>
              <article className="card">
                <svg viewBox="0 0 200 110" aria-hidden="true" className="card__fig">
                  {[0, 1, 2, 3, 4, 5].map((i) => <rect key={i} x={14 + i * 30} y="40" width="24" height="30" className={i > 3 ? "fig-missing" : "fig-box"} />)}
                  <text x="14" y="95" className="fig-t">4 of 6 received</text></svg>
                <h3>Short at the gate</h3>
                <p>The slip is signed at the gate, and only later does someone find two PDUs missing against the order.</p>
              </article>
              <article className="card">
                <svg viewBox="0 0 200 110" aria-hidden="true" className="card__fig">
                  <rect x="20" y="15" width="110" height="80" className="fig-room" />
                  <rect x="70" y="40" width="110" height="36" rx="3" className="fig-stamp" transform="rotate(-8 125 58)" />
                  <text x="82" y="64" className="fig-stamp-t" transform="rotate(-8 125 58)">REVISE</text></svg>
                <h3>Installed before approval</h3>
                <p>The submittal came back revise and resubmit. The drives were already on the wall.</p>
              </article>
            </div>
          </div>
        </section>

        <section className="band band--tall" id="how">
          <div className="wrap glass">
            <h2>How a check works</h2>
            <Steps />
          </div>
        </section>

        <section className="band" id="evidence">
          <div className="wrap split glass">
            <div>
              <h2>Every answer shows where it came from</h2>
              <p className="sub">The verdict cites the drawing sheet, the order line, the submittal revision and the spot in the photo it read. An engineer can check it in one glance, and Amber can trust it without one.</p>
              <ul className="ticks">
                <li>The model transcribes; plain code decides</li>
                <li>Below 75% confidence, a person decides</li>
                <li>Nothing outside your records is ever named</li>
              </ul>
            </div>
            <div className="evidence" data-ui>
              <svg viewBox="0 0 400 170" className="evidence__shot" role="img" aria-label="The nameplate photo with the model number the model read boxed in red">
                <rect x="1" y="1" width="398" height="168" className="es-bg" />
                <rect x="30" y="18" width="340" height="134" rx="6" className="es-plate" />
                <text x="48" y="48" className="es-t es-t--b">ARCTON THERMAL</text>
                <text x="48" y="78" className="es-t">MODEL NO.</text>
                <text x="170" y="78" className="es-t es-t--m">ATC-0910-W</text>
                <text x="48" y="106" className="es-t">CAPACITY</text>
                <text x="170" y="106" className="es-t es-t--m">900 TR</text>
                <rect x="290" y="112" width="64" height="28" className="es-sticker" />
                <text x="300" y="132" className="es-t es-t--m">CH-2</text>
                <rect x="162" y="60" width="128" height="26" className="es-box" />
                <rect x="284" y="106" width="76" height="40" className="es-box" />
              </svg>
              <Tag v={SAMPLE} />
            </div>
          </div>
        </section>

        <section className="band" id="verdicts">
          <div className="wrap glass">
            <h2>Seven verdicts, each with a next step</h2>
            <ul className="verdicts" data-ui>
              {VERDICTS.map((v) => {
                const I = STATUS[v.c].icon;
                return (
                <li key={v.w} className={`vt vt--${v.tone}`}>
                  <span className="vt__hole" aria-hidden="true" />
                  <I size={26} aria-hidden="true" className="vt__icon" />
                  <strong>{v.w}</strong>
                  <span>{v.m}</span>
                </li>
                );
              })}
            </ul>
          </div>
        </section>

        <section className="band band--ink" id="amber">
          <div className="wrap split glass">
            <div>
              <h2>Built for Amber to call</h2>
              <p className="sub">Plumbline runs as an MCP server. Amber sends photos and a room; it gets JSON back with every verdict, its evidence and its confidence, plus drafts that wait for a person.</p>
              <AmberDiagram />
            </div>
            <pre className="code mono" aria-label="Example MCP call and reply">{`check_photos(
  image_paths=["ch2.jpg"],
  room_id="L3-PR-02")

{ "status": "WRONG_LOCATION",
  "tag": "CH-2",
  "po_ref": "PO-4471#L1",
  "confidence": 1.0,
  "evidence": [
    { "source": "drawing",
      "ref": "M-401 eq.schedule CH-2" },
    { "source": "photo",
      "ref": "IMG_7eea0183" } ],
  "actions": [{ "kind": "HOLD_TAG",
    "requires_approval": true }] }`}</pre>
          </div>
        </section>

        <section className="band" id="results">
          <div className="wrap glass">
            <h2>Measured on a project it never saw</h2>
            <p className="sub">Project Beta has different tags, rooms and makers, photographed clean and degraded. Its one false match, a room sign read by name, was fixed and re-checked.</p>
            <div className="results-grid">
              <dl className="stats">
                <div><dt>Checks exactly right</dt><dd><Counter to={34} /><small>/35</small></dd></div>
                <div><dt>Seconds per check</dt><dd><Counter to={6.4} decimals={1} /></dd></div>
                <div><dt>Cost per check</dt><dd><Counter to={0.0013} decimals={4} prefix="$" /></dd></div>
                <div><dt>Tests passing</dt><dd><Counter to={72} /></dd></div>
              </dl>
              <svg viewBox="0 0 420 300" className="chart" role="img"
                aria-label={"Precision and recall per verdict: " + MEASURED.map(([w, p, r]) => `${w} ${p.toFixed(2)} and ${r.toFixed(2)}`).join("; ")}>
                <text x="0" y="14" className="chart__k">precision</text>
                <rect x="78" y="5" width="14" height="10" className="chart__p" />
                <text x="104" y="14" className="chart__k">recall</text>
                <rect x="152" y="5" width="14" height="10" className="chart__r" />
                {MEASURED.map(([w, p, r], i) => {
                  const y = 40 + i * 42;
                  return (
                    <g key={w}>
                      <text x="0" y={y + 13} className="chart__l">{w}</text>
                      <rect x="150" y={y} width={250 * p} height="12" className="chart__p" />
                      <text x={150 + 250 * p + 6 > 392 ? 392 : 150 + 250 * p + 6} y={y + 11} className="chart__v">{p < 1 ? p.toFixed(2) : ""}</text>
                      <rect x="150" y={y + 15} width={250 * r} height="12" className="chart__r" />
                      <text x={150 + 250 * r + 6 > 392 ? 392 : 150 + 250 * r + 6} y={y + 26} className="chart__v">{r < 1 ? r.toFixed(2) : ""}</text>
                    </g>
                  );
                })}
              </svg>
            </div>
            <div className="sr-only"><table>
              <caption>Precision and recall per verdict on held-out Project Beta</caption>
              <thead><tr><th scope="col">Verdict</th><th scope="col">Precision</th><th scope="col">Recall</th></tr></thead>
              <tbody>{MEASURED.map(([w, p, r]) => (
                <tr key={w}><th scope="row">{w}</th><td>{p.toFixed(2)}</td><td>{r.toFixed(2)}</td></tr>))}</tbody>
            </table></div>
            <div className="close">
              <p className="close__line">Check your first delivery from your phone, at the gate or in the plant room.</p>
              <Link className="btn btn--primary" to="/app">Start a check <ArrowRight size={20} aria-hidden="true" /></Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="foot glass">
        <div className="wrap foot__in">
          <span className="brand"><Mark size={22} /> Plumbline</span>
          <span>Built for the Kaya AI Grand Challenge 2026. Project data shown here is synthetic and documented in the repository.</span>
          <a href={REPO}><GitBranch size={18} aria-hidden="true" /> Source code</a>
        </div>
      </footer>
    </>
  );
}
