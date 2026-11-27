# Kaya Grand Challenge Ed.2 — Track 02 entry: Plumbline

## Context
Solo student entry (+ Claude), Students division. Round 1 due **Sun 6 Dec 2026**; today 27 Nov → ~9 days. Cloud APIs only (no GPU → private-deployment angle dropped). Goal: top-10 selection.

Chosen: **Track 02 Contextual Intelligence — site-to-system check.** Judges (Kaya = construction procurement) want agents Amber can call: MCP, JSON out, a citation on every answer, confidence + human handoff, zero invented facts, no hardcoded answers, README, model/cost/latency stated. Points come from "deeper than API call": multimodal, document understanding, **record linking**. Track 02 extras: no real people, cite source for every answer, flag instead of guess.

## What it does (one job, done deep)
Phone on site → photo of nameplate / packing slip / delivery tag + where you stand (room tag photo or pick on plan) → agent answers **"Is this the right thing, in the right place, in the right quantity, and approved?"** → cited verdict per item + drafted next action.

Verdicts: `MATCH` · `SHORT n` / `OVER n` · `WRONG_LOCATION` (drawing says elsewhere) · `NOT_APPROVED` (submittal rejected/pending, or model ≠ approved submittal) · `SPEC_DEVIATION` (nameplate rating ≠ spec) · `CANNOT_MATCH` → human review. Never guesses.

Actions drafted (not sent; human approves): hold tag, shortage/discrepancy claim vs PO, back-order request payload for Amber, RFI draft.

**Twist (my call, correct me):** a persistent **site ledger**. Every observation is stored as evidence, so counts and status build up across partial deliveries over days ("PO-4471 L3: 4 on 2 Dec + 2 on 4 Dec = 6/6 ✓"), and the agent knows an item already flagged. Real sites get split shipments; demos rarely handle that. Stretch only if time: a synthetic-voice site-walk memo ("move CH-2 to level 4") → a decision record that conflicts with the drawing gets flagged.

## Design rules (anti-hallucination by construction)
- **LLM extracts, code decides.** Vision model returns structured fields + bounding-box region + per-field confidence. A deterministic matcher (normalised model numbers, fuzzy match with thresholds, quantity math, location lookup) makes every verdict. The LLM never names a product or record that isn't in the extracted text or the DB.
- Confidence = extraction confidence × match score; below threshold → `CANNOT_MATCH` + handoff.
- Every verdict carries `evidence[]`: `{source: photo|po|submittal|spec|drawing, ref: "PO-4471#L3" | "M-401 eq.schedule row CH-2" | "spec 23 64 16 §2.3.B" | "IMG_012 bbox[...]"}`.

## Architecture
```
plumbline/
  data/project_alpha/     # synthetic data-centre project: pos.csv, submittals.csv, spec/*.md|pdf,
                          #   drawings/ (equipment schedule + floor plan w/ room tags), photos/
  plumbline/
    schema.py             # pydantic: Observation, Extraction, Verdict, Evidence, ActionDraft
    extract.py            # Claude vision → Extraction (structured output)
    records.py            # load project records into SQLite
    match.py              # deterministic linking + verdict rules
    ledger.py             # SQLite evidence ledger (cumulative counts, idempotent by photo hash)
    actions.py            # hold tag / claim / back-order / RFI drafts
    mcp_server.py         # FastMCP tools: check_item, check_delivery, ledger_status, draft_action
    api.py                # FastAPI for the phone UI (same core functions)
  web/                    # single-screen mobile capture + evidence view (Vite + React)
  eval/                   # labelled cases w/ seeded errors → precision/recall, latency, cost
  README.md
```
Stack: Python 3.12 (uv), `mcp` (FastMCP), pydantic, rapidfuzz, SQLite, FastAPI; Claude `claude-opus-5-5` (effort `low`) for vision extraction via `client.beta.messages.parse` + server-side `fallbacks: "default"` ($4 in / $20 out per MTok, checked 2026-11-27). Eval may compare `claude-sonnet-5-5` for cost; switching is the owner's call. UI: React + lucide-react + motion, own palette/fonts, light+dark, 375 px.

## Data (honest provenance, stated in README)
- Synthetic "Project Alpha" data centre: ~40 PO lines (switchboards, chillers, CRAHs, UPS, PDUs, VFDs, panels), submittal log, short spec sections in CSI format, equipment schedule + plan.
- Photos: nameplates/packing slips/tags **we design and print, then photograph on phone** in varied light/angles. No real people. Optionally public manufacturer datasheets for spec fields, cited.
- Eval set: ~30 labelled cases, including seeded errors (wrong floor, short count, unapproved model, unreadable plate, never-seen item).

## 9-day schedule
| Day | Date | Deliverable |
|---|---|---|
| 1 | 27–28 Nov | Schema + synthetic project data + printed/photographed set |
| 2–3 | 29–30 Nov | `extract.py` + `match.py`, tests first on matcher rules |
| 4 | 1 Dec | Ledger (partial deliveries, idempotency) + MCP server |
| 5 | 2 Dec | Actions + handoff + citation rendering; end-to-end via MCP inspector |
| 6–7 | 3–4 Dec | Phone UI (design plan first), evidence view |
| 8 | 5 Dec | Eval harness numbers, README (models, cost, latency), deck 8–10 slides |
| 9 | 6 Dec | 5-min demo video, submit |

## Tools
superpowers `writing-plans` (detailed task plan after approval) · `claude-api` (model ids/pricing) · mattpocock `tdd` for matcher/ledger · `ui-ux-pro-max` + `frontend-design` + Watermelon MCP for UI · `diagram-design` for the architecture slide · `verification-before-completion`, `/ponytail-review`, `/impeccable audit` + screenshots at finish · claude-mem `work_state_write` for the day-by-day to-do.

## Verification
- `pytest` on matcher/ledger rules (wrong location, short, partial delivery sum, unapproved, below-threshold → CANNOT_MATCH).
- `eval/run.py` on unseen labelled photos → per-verdict precision/recall, mean latency, cost/run in README.
- MCP: connect via MCP Inspector / Claude Code, call `check_delivery` on a fresh photo, confirm JSON + evidence refs resolve to real rows.
- Phone UI: real phone at 375 px, both themes, screenshots.
- Restart server → ledger state intact, same photo twice → no double count.
