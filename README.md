# Plumbline

**Is this the right thing, in the right place, in the right quantity, and approved?**

Plumbline is a site-to-system check agent for construction and data-centre jobs (Kaya Grand Challenge, Track 02: Contextual Intelligence). Point a phone at an equipment nameplate, a packing slip or a room sign. Plumbline checks what it sees against the project's purchase orders, submittal log, spec and drawing equipment schedule. It returns a cited verdict for every item, plus draft next actions.

It runs as an **MCP server**, so Amber, or any MCP client, can call it directly.

```
photo of nameplate + room L3-PR-02
  -> CH-2  ATC-0910-W   WRONG_LOCATION   conf 0.95
       drawing  M-401 eq.schedule CH-2   "CH-2 scheduled for L4-PR-01"
       photo    IMG_3f2a91c0 bbox[...]   "observed in L3-PR-02"
  -> draft: HOLD CH-2: wrong location (needs approval)
```

## Verdicts

| Status | Meaning | Cited from |
|---|---|---|
| `MATCH` | right item, right room, approved, meets spec / quantity complete | PO line, drawing, photo |
| `WRONG_LOCATION` | drawing schedules this item somewhere else | drawing sheet + tag, photo |
| `NOT_APPROVED` | latest submittal is not approved, missing, or for a different model | submittal id + revision |
| `SPEC_DEVIATION` | a nameplate rating fails the spec or the scheduled capacity | spec section + clause, drawing |
| `SHORT` / `OVER` | received to date vs ordered, summed across split deliveries | PO line, ledger, slip photo |
| `CANNOT_MATCH` | unreadable, not on any PO, ambiguous, or low confidence; **a person must check** | photo region |

Each verdict carries a `confidence` (0–1). Anything under 0.75 becomes `CANNOT_MATCH` with `needs_human: true`. Plumbline flags; it never guesses.

## How it avoids making things up

1. **Claude only transcribes.** The vision model reads the photo into a fixed schema. Every field gets a confidence and a bounding box, and is left null when not legible. The model never sees the project records, so it cannot "find" a match.
2. **Code decides.** A deterministic matcher links the transcription to records:
   - It normalises model numbers and fixes OCR letter-for-digit slips.
   - Digits must match exactly, because 300 kVA and 350 kVA are different products.
   - It separates identical models on different PO lines by room or PO line number.
   - It assigns every verdict from real CSV rows.
3. **The ledger remembers.** A SQLite ledger stores every photo by hash:
   - Split deliveries add up across days (4 on Monday + 2 on Thursday = 6 of 6).
   - The same photo sent twice is never counted twice, and is never paid for twice.
   - State survives a restart.

## Quick start

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/).

Pick a model provider and put its settings in a `.env` file in the repo root. `.env` is gitignored.

```bash
# Option A: Anthropic API (default)
ANTHROPIC_API_KEY=sk-ant-...
# Option B: AI Pipe (aipipe.org, free student quota), no Anthropic key needed
PLUMBLINE_PROVIDER=aipipe
AIPIPE_TOKEN=...
# Optional: Groq as automatic fallback when the main provider fails
GROQ_API_KEY=...
```

```bash
uv sync
uv run pytest                                   # 64 tests, no network
uv run --env-file .env plumbline-mcp            # MCP server on stdio
```

Add to Claude Code (or any MCP client):

```bash
claude mcp add plumbline -- uv run --directory /path/to/plumbline --env-file .env plumbline-mcp
```

Try a photo without MCP:

```bash
uv run python -m plumbline.render data/project_alpha out/alpha      # synthetic labels to print or test with
uv run --env-file .env python -m plumbline.core data/project_alpha out/alpha/plates/CH-2.png L3-PR-02
```

### Phone page

A one-screen web page for the site team:
1. Pick the room.
2. Take photos.
3. Tap Check.

Each result shows as a site tag, with its sources listed underneath, plus draft actions to copy.

```bash
cd web && npm install && npm run build && cd ..
uv run --env-file .env plumbline-web            # serves the page and API on port 8000
```

Open `http://<laptop-ip>:8000` on a phone on the same Wi-Fi. The camera button works over plain http. Photos are shrunk to a 1600 px long side before upload, which keeps model cost down. API: `GET /api/project`, `POST /api/check` (`{images:[{data, media_type}], room_id}` returns `CheckResult`), `GET /api/flags`.

### Environment

| Variable | Default | Purpose |
|---|---|---|
| `PLUMBLINE_PROJECT` | `data/project_alpha` | folder with the five project CSVs |
| `PLUMBLINE_LEDGER` | `plumbline.db` | SQLite ledger path |
| `PLUMBLINE_PROVIDER` | `anthropic` | `anthropic`, `aipipe` or `groq` |
| `PLUMBLINE_MODEL` | `claude-opus-5-5` / `gpt-4.1-mini` | vision model; on AI Pipe, ids with a `/` (e.g. `anthropic/claude-haiku-5.5`) go through its OpenRouter route |
| `ANTHROPIC_API_KEY` | none | Claude API key (provider `anthropic`) |
| `AIPIPE_TOKEN` | none | AI Pipe token from aipipe.org/login (provider `aipipe`) |
| `GROQ_API_KEY` | none | Groq key from console.groq.com. When set, Groq is the automatic fallback: a failed or unusable reply from the main provider goes to Groq, and the result records `fallback_from` |
| `PLUMBLINE_GROQ_MODEL` | `qwen/qwen3.8-27b` | Groq vision model (Groq's free tier returns no cost, so Groq calls report $0) |

## MCP tools

| Tool | Input | Output |
|---|---|---|
| `check_photos` | `image_paths: list[str]`, `room_id?: str` | `CheckResult`: verdicts with evidence and confidence, draft actions, model, cost, latency |
| `ledger_status` | `po_id: str` | ordered vs received per PO line |
| `list_open_flags` | none | every item whose latest check is not `MATCH` |

Draft actions (`HOLD_TAG`, `SHORTAGE_CLAIM`, `BACKORDER_REQUEST`, `RFI`) always have `requires_approval: true`. Plumbline sends nothing by itself.

The output schema lives in `src/plumbline/schema.py`. It is shared by every tool, so another agent can chain on it.

## Model, cost, speed

| Provider | Model | Measured | Notes |
|---|---|---|---|
| AI Pipe (`PLUMBLINE_PROVIDER=aipipe`) | `gpt-4.1-mini` | **$0.0013 and 6.4 s per check** (eval) | used for the results below |
| Anthropic (default) | `claude-opus-5-5`, effort `low` | not yet measured; ≈ $0.01–0.03 per photo estimated | structured outputs, server-side refusal fallback |

- **What the model does:** reads the photo only.
- **Matcher, ledger and actions:** run locally in milliseconds, at no cost.
- **Comparing models:** use `uv run --env-file .env python eval/run.py --model <id>`.

## Evaluation (held-out project)

`data/project_beta` is a second project. It has different tags, rooms and manufacturers, and was never used while building prompts or rules. The eval has 35 cases (18 scenarios, each clean and degraded with blur, tilt, dim light and JPEG noise). Scenarios cover:
- clean matches
- wrong room
- pending, rejected and missing submittals
- a wrong model on a tagged unit
- low capacity and low voltage
- an ambiguous duplicate model
- an unknown model
- full and partial packing slips
- a room sign setting the location
- a photo of nothing

```bash
uv run python eval/build_beta.py     # renders case images, writes eval/cases_beta.jsonl
uv run python eval/run.py            # spends API credit (~35 calls)
```

The headline safety number is **false-MATCH**: a real problem reported as fine. `CANNOT_MATCH` is a safe miss, because a person looks at it.

### Results: `gpt-4.1-mini` via AI Pipe, 27 Nov 2026

| Metric | Value |
|---|---|
| Cases exactly right | **34 / 35** |
| False-MATCH (real problem called fine) | **1**, root-caused and fixed (see below) |
| `CANNOT_MATCH` rate | 12% (all expected: unknown model, ambiguous duplicate, photo of nothing) |
| Latency per check | mean 6.4 s, p90 8.4 s |
| Cost per check | $0.0013 |

| Verdict | Precision | Recall |
|---|---|---|
| `NOT_APPROVED` | 1.00 | 1.00 |
| `SPEC_DEVIATION` | 1.00 | 1.00 |
| `SHORT` | 1.00 | 1.00 |
| `CANNOT_MATCH` | 1.00 | 1.00 |
| `WRONG_LOCATION` | 1.00 | 0.83 |
| `MATCH` | 0.94 | 1.00 |

**The one miss.** In the degraded "room sign sets the room" case, the model read the sign's name ("WHITE SPACE A") instead of its code ("GF-WH-A"). The room stayed unknown, so the location check never ran, and a transformer in the wrong room came back `MATCH`. Two fixes:
- Room signs now match on code *or* name.
- If a room sign was sent but cannot be matched, a nameplate verdict is never `MATCH`. It becomes `CANNOT_MATCH: location not checked`.

Both room-sign cases were re-run after the fix and now return `WRONG_LOCATION`. A full re-run is due when the weekly AI Pipe quota resets. Raw output: `eval/results_gpt-4.1-mini.json`.

Before this run, an earlier run exposed a parsing bug: replies that left out fields not relevant to the photo were rejected. That is also fixed and covered by a test.

### Real photos (Project Gamma)

There are 14 real nameplate photos from Wikimedia Commons, all openly licensed and credited in `eval/real_photos/credits.json`:
- worn, rusted, embossed and non-English plates (motors, generators, transformers, a chiller, an EV charger cabinet);
- checked against synthetic orders and drawings for the products I could read with confidence;
- plates that can't be read or aren't on any order are expected to come back `CANNOT_MATCH`.

| Model | Exactly right | False-MATCH | Time per check | Notes |
|---|---|---|---|---|
| `gpt-4.1-mini` via AI Pipe | 12 / 14 | 0 | 9.9 s | run before two fixes (label words around model codes, part numbers vs descriptions); both misses were safe `CANNOT_MATCH`; re-run due |
| `qwen/qwen3.8-27b` via Groq free tier | 8 / 14 | 0 | 44.5 s | the fallback model: 3 rate-limit or request errors, weaker at reading model codes, never a wrong `MATCH` |

The real photos also exposed two matching bugs, fixed with tests:
- dual-rated plates ("230/400 V") were flagged as off spec;
- Cyrillic model numbers were compared on their digits alone.

## Data

All project data is synthetic and disclosed. Manufacturers and model numbers are fictional; spec numbering follows CSI MasterFormat. Photos are labels we render, print and photograph ourselves, with no people in frame. See [`data/README.md`](data/README.md).

## Limits (honest list)

- No unit conversion: a nameplate in kW is not compared against a spec in TR. It is skipped, not guessed.
- Identical untagged units on two PO lines with no room given go to a person (`CANNOT_MATCH: ambiguous`).
- A tag sticker photo with no readable model number goes to a person.
- The phone UI is a separate deliverable (next plan).
