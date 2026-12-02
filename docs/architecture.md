# Architecture

Plumbline has one core and two front doors:

```
Phone web app ──POST /api/check──▶ web.py (Starlette) ─┐
                                                       ├─▶ core.check_photos ─▶ CheckResult
Amber / MCP client ──stdio or HTTP──▶ mcp_server.py ───┘        │      ▲
                                                                │      │
                              photo bytes only                  ▼      │ verdicts, evidence, drafts
                         ┌──────────────── extract.py ◀─────────┤
                         │  vision model (AI Pipe gpt-4.1-mini,  │
                         │  Groq fallback, or Anthropic)          │
                         └─▶ Extraction (fields, confidence, bbox)│
                                                                ▼
                     records.py (CSV) ──▶ match.py (deterministic) ──▶ actions.py (draft templates)
                                                                │
                                                       ledger.py (SQLite)
```

| Module | Job | Uses an LLM? |
|---|---|---|
| `images.py` | validate photos at the trust boundary: base64, real image signature, 10 MB cap, 6 per check | no |
| `auth.py` | shared-key check for `/api` and remote MCP; refuses tunnelled requests when no key is set | no |
| `extract.py` | photo → `Extraction`; providers, fallback, retries, usage and cost | **yes, transcription only** |
| `records.py` | load the five project CSVs | no |
| `normalize.py` | model-number normalisation, OCR digit fixes, fuzzy score | no |
| `match.py` | link a reading to a PO line; location, submittal, spec and quantity rules | no |
| `actions.py` | draft hold tags, shortage claims, back-order requests, RFIs | no |
| `ledger.py` | photos, receipts, checks; idempotent by photo hash | no |
| `core.py` | one check, end to end | no (calls `extract.py`) |
| `mcp_server.py` | MCP tools, stdio and Streamable HTTP | no |
| `web.py` | REST API and the built web app | no |

## One check, step by step (`core.check_photos`)

1. **Load records** from `PLUMBLINE_PROJECT`: `pos.csv`, `submittals.csv`, `schedule.csv`, `spec_reqs.csv`, `rooms.csv`.
2. **Read each photo.** Hash it (SHA-256). If the ledger already has a reading for that hash, reuse it (no model call, `calls[i].cached = true`). Otherwise send **only the image** to the vision model with a fixed transcription prompt. The model returns `doc_type` (nameplate, packing slip, delivery tag, room sign, unknown), manufacturer/model/serial/tag/PO/room fields, ratings and slip lines, each with a self-reported confidence and an approximate bounding box, and an overall legibility. A refusal or unparseable reply becomes an empty reading and is not cached.
3. **Room.** Use the room the user picked. If none, a room-sign photo sets it when its code or name matches a known room. If a sign was sent but matches nothing, no nameplate in that check can be `MATCH`.
4. **Route each photo.**
   - Room sign: recorded only.
   - Unknown type, or legibility under 0.4: `CANNOT_MATCH`.
   - Packing slip: each line is linked to a PO line; confidently linked quantities are recorded in the ledger once per photo; each line is judged against the running total (`SHORT`, `OVER`, `MATCH`).
   - Nameplate or delivery tag: judged as below.
5. **Link to a PO line** (`match.link`): an exact tag wins; otherwise the model number is fuzzy-matched (OCR-aware, any digit mismatch scores ≤ 0.5); near-ties are settled by room, or the item goes to a person as `ambiguous`.
6. **Confidence gate.** `confidence = extraction_confidence × match_score`. Under 0.75 → `CANNOT_MATCH`, `needs_human: true`.
7. **Rules**, each citing the record row it used and the photo region:
   - tag must be on the drawing equipment schedule, else `CANNOT_MATCH: not_on_drawing`;
   - schedule room ≠ observed room → `WRONG_LOCATION`;
   - latest submittal revision not approved, missing, or for another model → `NOT_APPROVED`;
   - each spec requirement for the equipment type (min / max / eq, dual ratings, capacity from the schedule) → `SPEC_DEVIATION`; a rating read with confidence under 0.75, or in a different unit, is skipped, never assumed.
8. **Verdict** = the most severe finding; `MATCH` only when nothing failed.
9. **Draft actions** from fixed templates, all `requires_approval: true`.
10. **Store** the result in the ledger (`checks` table) for History, `get_check`, `recent_checks` and the site board.

## What is observed, expected and derived

Every `Evidence` item has a `source` and a computed `role`:

| role | sources | meaning |
|---|---|---|
| `observed` | `photo` | what the model read, with the photo id and approximate box |
| `expected` | `po`, `submittal`, `spec`, `drawing` | a row from the project records; the reference is built in code from that row |
| `derived` | `ledger` | a running total Plumbline computed (received to date) |

The model never writes a record reference.

## Trust boundary

Untrusted input enters at `web.py` and `mcp_server.py`. Both validate photos with `images.py` before any model call. With `PLUMBLINE_API_KEY` set, both require it. Remote MCP callers cannot pass file paths. Errors returned to callers are short messages; stack traces stay in the server log.
