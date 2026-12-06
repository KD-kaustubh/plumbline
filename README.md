# Plumbline

**Is this the right thing, in the right place, in the right quantity, and approved?**

Plumbline is a construction-site verification agent (Kaya AI Grand Challenge 2026, Track 02: Contextual Intelligence). It connects physical evidence from site photographs with structured project and procurement records. It reads a photo of an equipment nameplate, a packing slip or a room sign, checks what it read against the project's purchase orders, submittal log, spec requirements and drawing equipment schedule using deterministic rules, and returns evidence-backed findings. When it is not sure, it hands the item to a person instead of guessing.

It runs as an **MCP server**, so Amber, or any MCP client, can discover and call it, and as a phone web app for the site team.

```
photo of nameplate + room L3-PR-02
  -> CH-2  ATC-0910-W   WRONG_LOCATION   confidence 0.95
       drawing  M-401 eq.schedule CH-2   "CH-2 scheduled for L4-PR-01"     (expected, from the schedule row)
       photo    IMG_3f2a91c0 bbox[...]   "observed in L3-PR-02"            (observed, read from the photo)
  -> draft: HOLD CH-2: wrong location (needs a person's approval)
```

## The problem

A crew is about to install a chiller in a level-3 plant room. It is the right model, but the drawings put it on level 4, and nobody notices until it is bolted in. A delivery is signed for at the gate and only later found two items short. A unit arrives whose submittal was never approved. These are hundreds of small checks a day, made from memory and phone calls, and each one that slips costs rework, delay or money.

**Who it is for:** the site engineer, foreman or storekeeper standing in front of the equipment with a phone, and Amber (Kaya's procurement agent), which can call Plumbline to verify what the site actually shows.

## Verdicts

The app shows three answers first: **PASS**, **HOLD** or **REVIEW**. The backend codes underneath are unchanged:

| App shows | Backend status | Meaning | Cited from |
|---|---|---|---|
| PASS | `MATCH` | right item, right room, approved, meets spec / quantity complete | PO line, schedule row, photo |
| HOLD | `WRONG_LOCATION` | the drawing schedule puts this item somewhere else | schedule row (sheet + tag), photo |
| HOLD | `NOT_APPROVED` | latest submittal is not approved, missing, or for a different model | submittal id + revision, photo |
| HOLD | `SPEC_DEVIATION` | a nameplate rating fails the spec or the scheduled capacity | spec section + clause, schedule row, photo |
| HOLD | `SHORT` / `OVER` | received to date vs ordered, summed across split deliveries | PO line, ledger, slip photo |
| REVIEW | `CANNOT_MATCH` | unreadable, not on any PO, ambiguous, or low confidence; **a person must check** | photo region |

Each verdict carries a `confidence` (0–1): the model's own reading confidence for the fields used, multiplied by how closely they matched a record. Both parts are returned separately (`extraction_confidence`, `match_score`). Anything under **0.75** becomes `CANNOT_MATCH` with `needs_human: true`. The reading confidence is self-reported by the model and **not calibrated** against ground truth; treat the number as a ranking, not a probability.

## How it avoids making things up

1. **The model only transcribes.** The vision model reads the photo into a fixed schema (`Extraction` in `src/plumbline/schema.py`). Every field has a confidence and a bounding box and is null when not legible. **The model never sees the project records**, so it cannot "find" a match or name a record.
2. **Code decides.** A deterministic matcher (`src/plumbline/match.py`) links the transcription to records:
   - It normalises model numbers and fixes OCR letter-for-digit slips.
   - Digits must match exactly, because 300 kVA and 350 kVA are different products.
   - It separates identical models on different PO lines by room or PO line number, and hands them to a person when it cannot.
   - Every record reference in a finding is built from the CSV row it matched.
3. **The ledger remembers.** A SQLite ledger stores every photo by hash:
   - Split deliveries add up across days (4 on Monday + 2 on Thursday = 6 of 6).
   - The same photo sent twice is never counted twice, and is never paid for twice.
   - Every check is stored and can be read back later (`get_check`, `recent_checks`, History screen). State survives a restart.

Every piece of evidence has a `role`: `observed` (read from the photo by the model), `expected` (a project record row) or `derived` (counted by Plumbline from the ledger).

## Architecture

```mermaid
flowchart LR
  P[Phone web app] -->|POST /api/check, base64| W[Web API<br/>Starlette]
  A[Amber / any MCP client] -->|stdio or Streamable HTTP| M[MCP server]
  W --> C[core.check_photos]
  M --> C
  C -->|photo bytes only| X[Vision extractor<br/>AI Pipe gpt-4.1-mini<br/>Groq fallback]
  X -->|Extraction: fields + confidence + bbox| C
  C --> D[Deterministic matcher<br/>link, rules, quantities]
  R[(Project records<br/>CSV: POs, submittals,<br/>schedule, spec, rooms)] --> D
  D --> V[CheckResult<br/>verdicts + evidence + drafts]
  C <--> L[(SQLite ledger<br/>photos, receipts, checks)]
```

More detail, including the step-by-step pipeline: [`docs/architecture.md`](docs/architecture.md).

**Important scope note.** Project records are **structured CSV files** (purchase orders, submittal log, drawing equipment schedule, spec requirements, rooms). Plumbline does **not** read drawing PDFs, spec PDFs or submittal documents. Its document understanding is of site photos: nameplates, packing slips and room signs. See [`data/README.md`](data/README.md).

## Quick start

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/); Node.js for the web app (built and tested with Node 26).

Put the provider settings in a `.env` file in the repo root (`.env` is gitignored; never commit it):

```bash
# Option A (what the measurements below used): AI Pipe, OpenAI route
PLUMBLINE_PROVIDER=aipipe
AIPIPE_API_KEY=...            # the older name AIPIPE_TOKEN still works
# Optional: a second AI Pipe account, tried when the first fails (bad/expired key, rate limit, quota, outage)
AIPIPE_API_KEY_SECONDARY=...
# Option B: Anthropic API (the code default when PLUMBLINE_PROVIDER is unset; not yet measured)
ANTHROPIC_API_KEY=...
# Optional: Groq as the automatic fallback when the main provider fails
GROQ_API_KEY=...
# Needed for anything other than laptop-only use (phone on Wi-Fi, tunnel, remote MCP)
PLUMBLINE_API_KEY=<a long random string, e.g. from: python -c "import secrets; print(secrets.token_urlsafe(32))">
```

```bash
uv sync
uv run pytest                                   # the full suite; no network, no model calls
```

### Run the web app

```bash
cd web && npm install && npm run build && cd ..
uv run --env-file .env plumbline-web            # http://127.0.0.1:8000 (laptop only)
```

Open `http://127.0.0.1:8000`. To use a phone on the same Wi-Fi, set `PLUMBLINE_API_KEY` and `PLUMBLINE_HOST=0.0.0.0`, restart, and open `http://<laptop-ip>:8000`; the app asks for the key once and keeps it in that browser. Step-by-step guide: [`docs/phone-testing.md`](docs/phone-testing.md). Without a key the server refuses to listen on the network and refuses requests that arrive through a proxy or tunnel.

Screens: **Dashboard** (today's numbers, what needs attention), **Inspect** (room, photos from camera, gallery, drag-and-drop or paste, then the check), **History** (every check, searchable and filterable by PASS/HOLD/REVIEW), **Site board** (open flags and delivered vs ordered per PO line). Photos are shrunk to 1600 px on the long side (JPEG 0.85) before upload, which keeps model cost down. Light and dark themes; reduced motion is respected.

Frontend development with hot reload: `cd web && npm run dev` (proxies `/api` to port 8000).

### Run the MCP server

```bash
uv run --env-file .env plumbline-mcp            # stdio (default)
claude mcp add plumbline -- uv run --directory /path/to/plumbline --env-file .env plumbline-mcp
```

Remote mode (opt-in, needs `PLUMBLINE_API_KEY`; binds to 127.0.0.1 unless you pass `--host`):

```bash
uv run --env-file .env plumbline-mcp --http                     # http://127.0.0.1:8765/mcp
```

Every HTTP request needs `Authorization: Bearer $PLUMBLINE_API_KEY`. Setup for clients, tool schemas and examples: [`docs/mcp.md`](docs/mcp.md).

### Try a photo without MCP or the app

```bash
uv run python -m plumbline.render data/project_alpha out/alpha      # synthetic labels to print or test with
uv run --env-file .env python -m plumbline.core data/project_alpha out/alpha/plates/CH-2.png L3-PR-02
```

## MCP tools

| Tool | Input | Output |
|---|---|---|
| `check_images` | `images: [{data: base64, media_type?}]` (1–6, each ≤10 MB), `room_id?` | `CheckResult` |
| `check_photos` | `image_paths: list[str]` (local files; **stdio only**, refused over HTTP), `room_id?` | `CheckResult` |
| `get_check` | `check_id` | stored `CheckResult` + `at` + `worst` |
| `recent_checks` | `limit` (1–200, default 20) | list of stored checks, newest first |
| `ledger_status` | `po_id` | ordered vs received per PO line (empty list for an unknown PO) |
| `list_open_flags` | none | every item whose latest check is not `MATCH` |

All tools publish JSON input and output schemas. Errors come back as MCP tool errors with a plain message (bad image, too large, unknown check id, provider unreachable, ledger error), never a stack trace. Draft actions (`HOLD_TAG`, `SHORTAGE_CLAIM`, `BACKORDER_REQUEST`, `RFI`) always have `requires_approval: true`; Plumbline sends nothing by itself.

`CheckResult` (`src/plumbline/schema.py`) is shared by every tool and by the web API. Besides the verdicts it carries `calls`: one entry per photo with the provider, requested and answering model, any `fallback_from`, input/output tokens, cost, duration and whether the reading came from the ledger cache. Values a provider did not report are `null`, not zero. A full example: [`docs/example-result.json`](docs/example-result.json).

## Web API

| Route | Purpose |
|---|---|
| `GET /api/project` | project name and rooms |
| `POST /api/check` | `{images: [{data, media_type}], room_id}` → `CheckResult` |
| `GET /api/checks?limit=50` | stored checks, newest first (1–200) |
| `GET /api/flags` | open flags |
| `GET /api/ledger` | ordered vs received for every PO line |

With `PLUMBLINE_API_KEY` set, every `/api` route needs `Authorization: Bearer <key>` (or `X-Plumbline-Key: <key>`) and answers 401 otherwise. The static pages carry no data and stay public.

## Environment

| Variable | Default | Purpose |
|---|---|---|
| `PLUMBLINE_PROJECT` | `data/project_alpha` | folder with the five project CSVs |
| `PLUMBLINE_LEDGER` | `plumbline.db` | SQLite ledger path |
| `PLUMBLINE_PROVIDER` | `anthropic` | `anthropic`, `aipipe` or `groq` |
| `PLUMBLINE_MODEL` | `claude-opus-5-5` / `gpt-4.1-mini` | vision model; on AI Pipe, ids with a `/` go through its OpenRouter route |
| `ANTHROPIC_API_KEY` | none | provider `anthropic` |
| `AIPIPE_API_KEY` (or `AIPIPE_TOKEN`) | none | provider `aipipe` (aipipe.org); `AIPIPE_API_KEY` wins if both are set |
| `AIPIPE_API_KEY_SECONDARY` | none | a second AI Pipe account, tried after the first fails; `calls[].account` says which answered |
| `GROQ_API_KEY` | none | when set, Groq is the last fallback; the result's `calls[].fallback_from` and `calls[].fallback_reasons` name what failed and why |
| `PLUMBLINE_GROQ_MODEL` | `qwen/qwen3.8-27b` | Groq vision model |
| `PLUMBLINE_API_KEY` | none | shared access key for the web API and remote MCP |
| `PLUMBLINE_HOST` / `PLUMBLINE_PORT` | `127.0.0.1` / `8000` | web server bind address |
| `PLUMBLINE_MCP_HOST` / `PLUMBLINE_MCP_PORT` | `127.0.0.1` / `8765` | remote MCP bind address |

## Model, cost, speed

| Provider | Model | Status | Per check (one photo) |
|---|---|---|---|
| AI Pipe | `gpt-4.1-mini` | **measured** | real photos: mean 8.1 s, p90 11.5 s, $0.0026, ~4,600 input + ~460 output tokens. Synthetic labels: mean 8.7 s, p90 13.8 s, $0.0013, ~1,800 input + ~340 output tokens |
| Groq (fallback) | `qwen/qwen3.8-27b` | **measured** | real photos: mean 44.5 s on the free tier (rate limits); cost not reported by Groq, shown as `null` |
| Anthropic | `claude-opus-5-5`, effort `low` | **not measured** | estimate only: about $0.01–0.03 per photo from the published price table |

One model call per new photo (0 when the photo is already in the ledger, up to 6 per check). On failure, one more call goes to Groq if configured; rate-limit errors are retried up to 4 times with the provider's `retry-after`. The matcher, ledger and draft actions run locally in milliseconds at no cost. Full report: [`docs/evaluation.md`](docs/evaluation.md).

## Evaluation

The headline safety number is **false-MATCH**: a real problem reported as fine. `CANNOT_MATCH` is a safe miss, because a person looks at it.

| Set | Images | Model | Date | Exactly right | False-MATCH | False-HOLD | Errors | Result file |
|---|---|---|---|---|---|---|---|---|
| **Gamma (real photos)** | 13 public Wikimedia Commons photos, 14 cases | `gpt-4.1-mini` | 2026-11-29 | **14 / 14** | **0** | 0 | 0 | `eval/results_gamma_gpt-4.1-mini_2026-11-29.json` |
| Gamma (real photos) | same | `qwen/qwen3.8-27b` (Groq) | 2026-11-28 | 8 / 14 | 0 | 0 | 3 | `eval/results_gamma_qwen_qwen3.8-27b.json` |
| **Beta (synthetic, held out), after the fix** | 35 cases rendered and degraded in code | `gpt-4.1-mini` | 2026-12-02 | **34 / 35** | **0** | 0 | 1 (provider timeout) | `eval/results_beta_gpt-4.1-mini_2026-12-02.json` |
| Beta, before the fix | same | `gpt-4.1-mini` | 2026-11-27 | 34 / 35 | 1 | 0 | 0 | `eval/results_beta_gpt-4.1-mini.json` |

- **Beta** covers clean matches, wrong room, pending/rejected/missing submittals, a wrong model on a tagged unit, low capacity and low voltage, an ambiguous duplicate model, an unknown model, full and partial packing slips, a room sign setting the location, and a photo of nothing, each clean and degraded (tilt, blur, dim light, JPEG noise).
- **The Beta false-MATCH:** in the degraded "room sign sets the room" case the model read the sign's name instead of its code, the room stayed unknown, the location check never ran, and a transformer in the wrong room came back `MATCH`. Fixed in code: signs match on code *or* name, and when a sign was sent but matched no room, a nameplate can never be `MATCH` (it becomes `CANNOT_MATCH: location not checked`). The full 35-case re-run after the fix (2026-12-02) has **no false-MATCH**; both room-sign cases return `WRONG_LOCATION`.
- **The one Beta miss on 2026-12-02 is not a verdict:** `xfmr2_wrong_room_degraded` hit the 120 s read timeout talking to the provider and is counted as an error. Re-run alone, it returned the expected `WRONG_LOCATION` (`eval/results_beta_retry_timeout_gpt-4.1-mini_2026-12-02.json`); the official result stays 34/35.
- **Gamma** is small (14 cases), so treat 14/14 as encouraging, not as a precise accuracy figure. 8 of its 14 cases are expected `CANNOT_MATCH` (unreadable or not on any order).

```bash
uv run python eval/build_beta.py                                     # renders Beta images, writes eval/cases_beta.jsonl
uv run --env-file .env python eval/run.py                            # Beta (~35 model calls)
uv run --env-file .env python eval/run.py --project data/project_gamma --cases eval/cases_gamma.jsonl   # Gamma (~14 calls)
```

Results are written to `eval/results_<set>_<model>_<date>.json` with per-case predictions, the model that answered, tokens and latency.

## Data

All project records are synthetic and disclosed; Gamma's orders reference real products seen in public photos. See [`data/README.md`](data/README.md) for how every dataset was made, and `eval/real_photos/credits.json` for photo licences and authors.

## Security

- Secrets live in `.env` (gitignored). The frontend contains no key; the user types it once and it stays in that browser's local storage.
- `PLUMBLINE_API_KEY` protects every `/api` route and the remote MCP endpoint (constant-time comparison; the key is never logged or echoed).
- Without a key: the web server binds to 127.0.0.1, refuses to bind to a network address, refuses requests carrying proxy/tunnel headers, and refuses any `Host` other than `localhost`/`127.0.0.1`/`::1` (so a web page using DNS rebinding cannot read the API); `plumbline-mcp --http` refuses to start.
- `POST /api/check` accepts only `Content-Type: application/json`, so another website cannot trigger a check (and spend model credit) with a plain form or `text/plain` request.
- A missing provider credential gives a clear error naming the variable to set (HTTP 503 / MCP tool error), never a crash.
- Remote MCP callers can only send image bytes (`check_images`); `check_photos` (local paths) is refused over HTTP. Images are checked by their bytes (JPEG/PNG/WebP/GIF signature), size-capped and base64-validated before any model call.
- Not done: per-user accounts, rate limiting, HTTPS termination (use a tunnel or reverse proxy that provides TLS), and key rotation tooling. A shared key is a demo-grade control.

## Limits (honest list)

- Records are CSV tables; drawings, specs and submittals are not read from PDFs.
- No unit conversion: a nameplate in kW is not compared against a spec in TR. It is skipped, not guessed.
- Identical untagged units on two PO lines with no room given go to a person (`CANNOT_MATCH: ambiguous`).
- A tag sticker photo with no readable model number goes to a person.
- Model confidence is self-reported and uncalibrated.
- The photo bounding box comes from the model and is approximate.
- The ledger cache is keyed by photo hash only: after switching models, a photo already seen reuses its earlier reading.
- One check runs at a time per server (a single SQLite connection behind a lock).
- Remote MCP over HTTP is tested on one machine (automated tests against 127.0.0.1), not yet across a network.

## License

MIT. See [`LICENSE`](LICENSE). Third-party photos in `eval/real_photos/` keep their own Creative Commons licences, listed in `eval/real_photos/credits.json`.

## Docs

[`docs/architecture.md`](docs/architecture.md) · [`docs/mcp.md`](docs/mcp.md) · [`docs/evaluation.md`](docs/evaluation.md) · [`docs/example-result.json`](docs/example-result.json) · [`docs/demo.md`](docs/demo.md) · [`docs/phone-testing.md`](docs/phone-testing.md) · [`docs/pitch-deck-outline.md`](docs/pitch-deck-outline.md) · [`docs/submission-checklist.md`](docs/submission-checklist.md)
