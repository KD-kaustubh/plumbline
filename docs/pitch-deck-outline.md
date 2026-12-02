# Pitch deck: 9 slides

**Track 02: Contextual Intelligence.** The problem: verifying that equipment seen on a construction site is the right item, in the right place, and matches the procurement and project records.

**Positioning (use on slide 1 and in the submission text):** Plumbline is a construction-site verification agent that connects physical evidence from site photographs with structured procurement and project records.

**Design direction for every slide:**
- Use the app's own look: charcoal and paper backgrounds, the hi-vis yellow HOLD tag, and the red-line underline.
- Type: Onest for headings, JetBrains Mono for references.
- One idea per slide, real screenshots instead of icons, and no stock photos of people.

**Do not claim any of these** (none of them are true yet):
- reading drawing or spec PDFs;
- fully autonomous procurement;
- calibrated confidence;
- general accuracy beyond the measured sets;
- production deployment;
- remote MCP verified between two machines.

---

### 1. Plumbline: is this the right thing, in the right place?
- **On the slide:** product name, the positioning line, and "Track 02 · Contextual Intelligence". Name, Student division, college.
- **Visual:** the HOLD evidence sheet screenshot from a phone (CH-2, wrong room).
- **Speaker notes:** "Plumbline checks what the site shows against what the project's records say, and it tells you where each answer came from."

### 2. The problem: site evidence never meets the records
- **On the slide:** three real failure moments:
  - the chiller bolted in on the wrong floor;
  - the delivery signed for two items short;
  - the unit whose submittal was sent back.
- **Visual:** a phone photo on one side, a stack of PO, schedule and submittal rows on the other, with a gap between them.
- **Speaker notes:** "The records exist. The people on site exist. The connection is someone's memory or a phone call."

### 3. Why today's workflow struggles
- **On the slide:**
  - the records are spread over half a dozen systems;
  - checks are made under time pressure;
  - nobody keeps evidence of what was checked;
  - a missed check is found weeks later, as rework.
- **Visual:** a simple timeline: delivery → install → discovery → rework, with the cost growing.
- **Speaker notes:** "None of these checks is hard. There are just hundreds of them a day, and each one needs context nobody has to hand."

### 4. The solution: photo in, cited verdict out
- **On the slide:**
  - take a photo of a nameplate, packing slip or room sign;
  - get back **PASS**, **HOLD** with a reason, or **REVIEW**;
  - every answer cites its source;
  - next steps come as drafts that a person approves.
- **Visual:** three app screenshots: Inspect → loader → results.
- **Speaker notes:** "Three answers a foreman can act on immediately. HOLD always says why: wrong room, not approved, off spec, short or over."

### 5. How the agent works: the model reads, code decides
- **On the slide:**
  1. The vision model transcribes the photo into fields, each with a confidence and an approximate box. It never sees the records.
  2. A deterministic matcher links the reading to a PO line (OCR-aware, and any digit mismatch counts as a different product), then checks the drawing-schedule room, the latest submittal, the spec clauses and delivered quantities.
  3. A ledger stores every check; split deliveries add up and duplicate slips never count twice.
- **Visual:** the architecture diagram from the README.
- **Speaker notes:** "This split is why it can't invent a match. The model never sees a record, and every record reference is built in code from a real row. Today the records are CSV tables; reading drawing and spec PDFs is future work."

### 6. Evidence, confidence and human handoff
- **On the slide:**
  - each piece of evidence is *observed* (photo), *expected* (record row) or *derived* (ledger count);
  - confidence = reading confidence × record match, shown split;
  - under 75% the item goes to a person;
  - unknown and ambiguous items always go to a person.
- **Visual:** the evidence sheet: a drawing row, a photo region, and the confidence note "Not a calibrated probability".
- **Speaker notes:** "The confidence is the model's own reading score times the match score. We say plainly that it isn't calibrated yet. The rule that matters: when unsure, flag."

### 7. Built for Amber: MCP
- **On the slide:**
  - six typed tools: `check_images`, `check_photos`, `get_check`, `recent_checks`, `ledger_status`, `list_open_flags`;
  - stdio locally; Streamable HTTP with a shared key for remote use;
  - the same JSON schema everywhere, including per-call model, tokens, cost and fallback.
- **Visual:** a screenshot of Claude Code listing the tools and showing a `check_images` result.
- **Speaker notes:** "Amber doesn't need our UI. It calls the tool and gets structured, cited JSON back. Remote HTTP is tested on one machine with automated tests; a cross-machine test is next."

### 8. Results, cost and limits (measured)
- **On the slide:**
  - **Real public photos (Gamma, 14 cases):** 14/14 right, 0 false passes; 8.1 s and $0.0026 per photo on `gpt-4.1-mini`.
  - **Held-out synthetic labels (Beta, 35 cases, after the fix):** 34/35, 0 false passes; the one miss was a provider timeout, not a wrong verdict. $0.0013 per case.
  - Fallback model (Groq qwen): 8/14, still 0 false passes, but slow.
  - Claude: cost estimated only.
- **Visual:** a two-row table, Gamma and Beta kept separate, with sample sizes.
- **Speaker notes:** "False pass is the metric we care about most, because it means a real problem was called fine. The sets are small, so these are honest early numbers, not a general accuracy claim."
- **Limits (small text on the same slide):** CSV records only, no unit conversion, uncalibrated confidence, one check at a time.

### 9. What's next
- **On the slide:**
  - next: read equipment schedules and spec tables from PDFs, calibrate confidence on a larger real-photo set, a delivery-gate mode for packing slips, and a two-machine MCP deployment with Amber;
  - links to the repo and the demo;
  - closing line: **"Plumbline flags; it never guesses."**
- **Visual:** the plumb-bob mark on charcoal.
- **Speaker notes:** "A small, honest agent that Amber can rely on for one job: checking that the site matches the records."
