# Plumbline Core (data, extraction, matcher, ledger, MCP, eval) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An MCP server that takes site photos (nameplate / packing slip / room tag) and returns cited, confidence-scored verdicts against a project's PO, submittal, spec and drawing records, with a persistent ledger for split deliveries and an eval on a held-out project.

**Architecture:** Claude vision only *extracts* fields (with per-field confidence + bbox) into a pydantic schema. Deterministic Python links extractions to records and decides every verdict, so nothing can be invented. A SQLite ledger makes receipts idempotent by photo hash and sums partial deliveries. FastMCP exposes the core; the phone UI (separate plan) calls the same core through FastAPI.

**Tech Stack:** Python 3.12, uv, pydantic v2, anthropic SDK, rapidfuzz, Pillow, mcp (FastMCP), pytest.

**Spec:** `docs/superpowers/specs/2026-11-27-plumbline-design.md`

**Scope note:** The phone UI (days 6–7) is a separate plan written after this core passes its eval, so the UI design plan (palette, fonts, one memorable element) is made against real outputs.

## Global Constraints

- Model: `claude-opus-5-5`, `output_config={"effort": "low"}`, via `client.beta.messages.parse(..., output_format=Extraction, betas=["server-side-fallback-2026-07-01"], fallbacks="default")`. Check `stop_reason == "refusal"` before reading `parsed_output`. No `temperature`, no `thinking` param.
- Price constants for cost reporting: input $4.00 / MTok, output $20.00 / MTok.
- LLM output never becomes a verdict, record ID, manufacturer or model directly; only `match.py` assigns verdicts, and only from DB rows.
- Every `Finding` has ≥1 `Evidence`. A finding with no evidence is a bug.
- `CONFIDENCE_THRESHOLD = 0.75`; below it → `CANNOT_MATCH`, `needs_human=True`.
- No real people in any data or photo. All project data synthetic; README states provenance.
- No git commits by the agent. User commits manually (personal rule). `git init` only.
- Tests never call the Anthropic API; they use `FakeExtractor` fixtures. Only `eval/run.py` and the manual smoke test spend money, and only after the user says go.

## Review Focus

1. **Same model on two PO lines** (e.g. two identical PDUs for different rooms): the matcher must pick by tag/room or return `CANNOT_MATCH` reason `ambiguous`, never pick the first. → test in Task 4.
2. **OCR confusion in model numbers** (`CVHF-0910` read as `CVHF-091O`, spaces, dashes): normalisation + fuzzy ≥ 90 should still link; a different real model (`CVHF-0770`) must not. → test in Task 3.
3. **Same photo submitted twice** (user taps twice, MCP retry): ledger must not double-count received quantity. → test in Task 5.
4. **Packing slip lists an item not on any PO**: reported as `CANNOT_MATCH` reason `not_on_po`, other lines on the slip still processed. → test in Task 4.
5. **Unreadable / non-equipment photo** (blurred plate, a selfie, a wall): extractor returns `doc_type="unknown"` or low confidence → single `CANNOT_MATCH` with photo evidence, no exception. → test in Task 6.

---

## File Structure

```
pyproject.toml
plumbline/
  __init__.py
  schema.py      # all pydantic models (shared JSON contract)
  records.py     # load project CSVs → Records dataclass with lookup dicts
  normalize.py   # model-number / tag normalisation + fuzzy score
  match.py       # extraction + records + ledger totals → list[ItemVerdict]
  ledger.py      # SQLite: observations, receipts; idempotent by sha256
  extract.py     # Extractor protocol, ClaudeExtractor, FakeExtractor
  actions.py     # deterministic ActionDraft templates from verdicts
  core.py        # check_photos(): wires extract → ledger → match → actions
  mcp_server.py  # FastMCP tools
data/
  project_alpha/   # dev project: pos.csv submittals.csv schedule.csv spec_reqs.csv rooms.csv
  project_beta/    # HELD OUT: same columns, different equipment/rooms; never used while tuning prompts
scripts/
  render_labels.py # records → printable nameplate / slip / room-tag PNGs (+ noisy variants)
eval/
  cases_beta.jsonl
  run.py
tests/
  fixtures/        # extraction JSONs for FakeExtractor
  test_*.py
README.md
```

---

### Task 1: Project scaffold + shared schema

**Files:**
- Create: `pyproject.toml`, `plumbline/__init__.py`, `plumbline/schema.py`, `tests/test_schema.py`, `.gitignore` (`.venv/`, `*.db`, `.env`, `__pycache__/`)

**Interfaces:**
- Produces (`plumbline/schema.py`):
  - `Field(BaseModel)`: `value: str | None`, `confidence: float` (0–1), `bbox: list[float] | None` (normalised `[x0,y0,x1,y1]`)
  - `Rating(BaseModel)`: `name: str`, `value: Field`, `unit: str | None`
  - `SlipLine(BaseModel)`: `description: Field`, `model: Field`, `qty: Field`, `tag: Field`
  - `Extraction(BaseModel)`: `doc_type: Literal["nameplate","packing_slip","delivery_tag","room_tag","unknown"]`, `manufacturer: Field`, `model: Field`, `serial: Field`, `tag: Field`, `po_ref: Field`, `room_id: Field`, `ratings: list[Rating]`, `lines: list[SlipLine]`, `legibility: float`
  - `Evidence(BaseModel)`: `source: Literal["photo","po","submittal","spec","drawing","ledger"]`, `ref: str`, `detail: str`
  - `Code = Literal["MATCH","SHORT","OVER","WRONG_LOCATION","NOT_APPROVED","SPEC_DEVIATION","CANNOT_MATCH"]`
  - `Finding(BaseModel)`: `code: Code`, `message: str`, `evidence: list[Evidence]` (validator: `len >= 1`)
  - `ItemVerdict(BaseModel)`: `tag: str | None`, `po_ref: str | None`, `status: Code`, `findings: list[Finding]`, `confidence: float`, `needs_human: bool`
  - `ActionDraft(BaseModel)`: `kind: Literal["HOLD_TAG","SHORTAGE_CLAIM","BACKORDER_REQUEST","RFI"]`, `title: str`, `body: str`, `refs: list[str]`, `requires_approval: Literal[True] = True`
  - `CheckResult(BaseModel)`: `check_id: str`, `room_id: str | None`, `verdicts: list[ItemVerdict]`, `actions: list[ActionDraft]`, `model: str`, `cost_usd: float`, `latency_ms: int`
  - `SEVERITY: dict[Code,int]` order: CANNOT_MATCH 6 > WRONG_LOCATION 5 > NOT_APPROVED 4 > SPEC_DEVIATION 3 > SHORT 2 > OVER 1 > MATCH 0; `worst(codes) -> Code`

- [ ] **Step 1:** `git init`; `uv init --package --name plumbline --python 3.12`; `uv add pydantic anthropic rapidfuzz pillow "mcp[cli]"`; `uv add --dev pytest`.
- [ ] **Step 2: Write failing tests** in `tests/test_schema.py`:

```python
def test_finding_requires_evidence():
    with pytest.raises(ValidationError):
        Finding(code="MATCH", message="ok", evidence=[])

def test_worst_picks_highest_severity():
    assert worst(["MATCH", "SHORT", "WRONG_LOCATION"]) == "WRONG_LOCATION"
    assert worst(["MATCH"]) == "MATCH"

def test_extraction_json_schema_is_strict_compatible():
    s = Extraction.model_json_schema()
    assert "doc_type" in s["required"]
```
- [ ] **Step 3:** Run `uv run pytest tests/test_schema.py -v` → FAIL (import error).
- [ ] **Step 4:** Implement `schema.py` per Interfaces.
- [ ] **Step 5:** Run again → PASS.

---

### Task 2: Synthetic project data + records loader

**Files:**
- Create: `data/project_alpha/{pos,submittals,schedule,spec_reqs,rooms}.csv`, `data/project_beta/` (same five files), `data/README.md` (provenance), `plumbline/records.py`, `tests/test_records.py`

**CSV columns (exact):**
- `pos.csv`: `po_id,line,tag,description,manufacturer,model,qty,unit,spec_section,need_by`
- `submittals.csv`: `submittal_id,rev,spec_section,tag,manufacturer,model,status,date` — status ∈ `APPROVED|APPROVED_AS_NOTED|REVISE_RESUBMIT|REJECTED|PENDING`
- `schedule.csv` (drawing equipment schedule): `tag,sheet,room_id,level,manufacturer,model,voltage,capacity,capacity_unit`
- `spec_reqs.csv`: `spec_section,clause,applies_to,parameter,op,value,unit` — `applies_to` = tag prefix (e.g. `CH`), `op` ∈ `eq|min|max`
- `rooms.csv`: `room_id,level,name`

**Content:** Alpha ≈ 40 PO lines across chillers (CH), CRAH, UPS, switchboards (SWBD), PDUs, VFDs, panelboards (PNL). Manufacturer names may be real brands; **model strings are our own synthetic designations, marked synthetic in `data/README.md`** (we must not claim real product data we didn't verify). Seed realistic traps: ≥2 identical models on different tags, one submittal `REVISE_RESUBMIT`, one superseded rev (rev 1 REJECTED, rev 2 APPROVED). Beta: ≈ 20 lines, different tags/rooms/models; created once, not opened while tuning prompts.

**Interfaces:**
- Produces (`plumbline/records.py`):
  - `@dataclass Records`: `po_lines: list[dict]`, `submittals: list[dict]`, `schedule: dict[str, dict]` (by tag), `spec_reqs: list[dict]`, `rooms: dict[str, dict]`
  - `load_records(project_dir: Path) -> Records` (csv.DictReader; `qty` → int)
  - `latest_submittal(records, tag: str) -> dict | None` (highest `rev`)
  - `po_ref(row) -> str` returns `f"{po_id}#L{line}"`

- [ ] **Step 1: Failing tests:** `test_load_alpha_counts` (≥ 35 PO lines, every PO tag present in schedule), `test_latest_submittal_picks_highest_rev` (on the seeded superseded tag → status `APPROVED`), `test_po_ref_format` (`"PO-4471#L3"`).
- [ ] **Step 2:** `uv run pytest tests/test_records.py -v` → FAIL.
- [ ] **Step 3:** Write the CSVs and `records.py`.
- [ ] **Step 4:** Run → PASS.

---

### Task 3: Normalisation + fuzzy scoring

**Files:** Create `plumbline/normalize.py`, `tests/test_normalize.py`

**Interfaces:**
- `norm(s: str | None) -> str` — uppercase, strip all non-alphanumerics; in **digit context only** map `O→0`, `I→1`, `S→5` (a char is in digit context if a neighbour is a digit).
- `score(a: str | None, b: str | None) -> float` — `0.0` if either empty; `1.0` if `norm` equal; else `rapidfuzz.fuzz.ratio(norm(a), norm(b)) / 100`.
- `FUZZY_MIN = 0.90`

- [ ] **Step 1: Failing tests:**

```python
def test_norm_strips_and_fixes_ocr():
    assert norm("cvhf-091O") == norm("CVHF 0910") == "CVHF0910"
def test_score_exact_after_norm():
    assert score("CVHF-0910", "cvhf 0910") == 1.0
def test_different_model_below_threshold():
    assert score("CVHF-0910", "CVHF-0770") < FUZZY_MIN
def test_empty_scores_zero():
    assert score(None, "X") == 0.0
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.

---

### Task 4: Matcher (verdict rules)

**Files:** Create `plumbline/match.py`, `tests/test_match.py`, `tests/fixtures/*.json` (hand-written `Extraction` JSONs against Alpha)

**Interfaces:**
- Consumes: `Extraction`, `ItemVerdict`, `Finding`, `Evidence`, `worst` (Task 1); `Records`, `latest_submittal`, `po_ref` (Task 2); `score`, `FUZZY_MIN` (Task 3).
- Produces:
  - `CONFIDENCE_THRESHOLD = 0.75`
  - `link(rec: Records, tag: str|None, model: str|None, room_id: str|None) -> tuple[dict|None, float, str|None]` → `(po_row, match_score, fail_reason)`. Order: exact tag → 1.0; else model score ≥ `FUZZY_MIN` over all PO lines; if >1 candidate within 0.03 of best, narrow by `schedule[tag].room_id == room_id`; still >1 → `(None, 0, "ambiguous")`; none → `(None, 0, "not_on_po")`.
  - `judge_nameplate(ex: Extraction, rec: Records, room_id: str|None, photo_ref: str) -> ItemVerdict`
  - `judge_slip(ex: Extraction, rec: Records, received: dict[str,int], photo_ref: str) -> list[ItemVerdict]` — `received` = ledger totals keyed by `po_ref`, **including** this slip.
- Rules (each adds a `Finding` with the evidence named):
  - confidence = `min(conf of fields used) × match_score`; `< CONFIDENCE_THRESHOLD` or link failed → single `CANNOT_MATCH` (evidence: photo bbox; reason in message), `needs_human=True`.
  - Location: `schedule[tag].room_id != room_id` (room_id known) → `WRONG_LOCATION`, evidence `drawing: "{sheet} eq.schedule {tag}"` + `photo`.
  - Approval: latest submittal missing, status not `APPROVED|APPROVED_AS_NOTED`, or `score(submittal.model, ex.model) < FUZZY_MIN` → `NOT_APPROVED`, evidence `submittal: "{submittal_id} rev {rev}"`.
  - Spec: for each `spec_reqs` row where tag starts with `applies_to` and a nameplate rating with matching `parameter` exists: compare numeric value by `op` → `SPEC_DEVIATION`, evidence `spec: "{spec_section} §{clause}"`. Rating missing → no finding (never assume).
  - Quantity (slip): `received[ref]` vs `po.qty` → `SHORT` (n remaining) / `OVER` / `MATCH`, evidence `po` + `ledger: "received {x}/{qty}"`.
  - No issue findings → one `MATCH` finding with po + drawing evidence. `status = worst(codes)`.

- [ ] **Step 1: Failing tests** (fixture names in parentheses):
  - `test_right_item_right_room_matches` (`ch2_plate.json`, room `L4-PR-01`) → `status == "MATCH"`, every finding has evidence.
  - `test_wrong_room_flags_location` (same fixture, room `L3-PR-02`) → `WRONG_LOCATION`; evidence refs include sheet + tag.
  - `test_revise_resubmit_is_not_approved` (tag with REVISE_RESUBMIT) → `NOT_APPROVED`.
  - `test_superseded_rev_uses_latest` → not `NOT_APPROVED`.
  - `test_rating_below_spec_min_deviates` (fixture with low capacity) → `SPEC_DEVIATION`, evidence `spec`.
  - `test_low_confidence_cannot_match` (model conf 0.5) → `CANNOT_MATCH`, `needs_human`.
  - `test_duplicate_model_resolved_by_room` and `test_duplicate_model_no_room_is_ambiguous` (Review Focus 1).
  - `test_slip_short_then_line_not_on_po` (`slip_partial.json` with one unknown line, `received={ref: 4}`, PO qty 6) → one `SHORT` with "2" in message + one `CANNOT_MATCH` reason `not_on_po` (Review Focus 4).
- [ ] **Step 2:** Run `uv run pytest tests/test_match.py -v` → FAIL.
- [ ] **Step 3:** Implement `match.py`.
- [ ] **Step 4:** Run → PASS.

---

### Task 5: Ledger

**Files:** Create `plumbline/ledger.py`, `tests/test_ledger.py`

**Interfaces:**
- `class Ledger(path: Path)` (stdlib `sqlite3`, creates tables on open):
  - `observations(sha256 TEXT PK, at TEXT, room_id TEXT, extraction_json TEXT)`; `receipts(sha256 TEXT, po_ref TEXT, qty INT, PRIMARY KEY(sha256, po_ref))`
  - `seen(sha256: str) -> bool`
  - `record(sha256: str, room_id: str|None, ex: Extraction, receipts: dict[str,int]) -> None` — `INSERT OR IGNORE` both tables.
  - `received(po_ref: str) -> int` and `totals() -> dict[str,int]`
  - `cached_extraction(sha256) -> Extraction | None` (lets a repeated photo skip the API call)

- [ ] **Step 1: Failing tests:** `test_partial_deliveries_sum` (two different hashes 4 + 2 → 6); `test_same_photo_twice_counts_once` (Review Focus 3); `test_survives_reopen` (close, new `Ledger(same path)`, totals unchanged).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.

---

### Task 6: Extractor (Claude vision) + core pipeline + actions

**Files:** Create `plumbline/extract.py`, `plumbline/actions.py`, `plumbline/core.py`, `tests/test_core.py`

**Interfaces:**
- `extract.py`:
  - `class Extractor(Protocol): def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]` (dict = `{"input_tokens", "output_tokens", "model"}`)
  - `ClaudeExtractor(model="claude-opus-5-5")` — base64 image block + text prompt; `client.beta.messages.parse(model, max_tokens=16000, output_config={"effort":"low"}, betas=["server-side-fallback-2026-07-01"], fallbacks="default", output_format=Extraction, messages=[...])`. On `stop_reason == "refusal"` return `Extraction(doc_type="unknown", legibility=0, ...)`. Prompt rules (exact intent): *transcribe only what is printed; leave a field null rather than infer; confidence reflects legibility of that field; bbox in 0–1 image coordinates.* No project data in the prompt (keeps it general to unseen projects).
  - `FakeExtractor(mapping: dict[str, Path])` — sha256 of image → fixture JSON; zero usage.
- `actions.py`: `draft_actions(verdicts: list[ItemVerdict], rec: Records) -> list[ActionDraft]` — WRONG_LOCATION→HOLD_TAG; SHORT→SHORTAGE_CLAIM **and** BACKORDER_REQUEST; NOT_APPROVED / SPEC_DEVIATION→RFI; MATCH/CANNOT_MATCH→none. Pure string templates citing evidence refs.
- `core.py`: `check_photos(images: list[tuple[bytes,str]], room_id: str|None, project_dir: Path, ledger: Ledger, extractor: Extractor) -> CheckResult`
  - per image: sha256 → `ledger.cached_extraction` or `extractor`; a `room_tag` extraction sets `room_id` when not given (its `room_id.value` must exist in `rec.rooms`, else ignored); nameplates → `judge_nameplate`; slips → `ledger.record` receipts first, then `judge_slip(received=ledger.totals())`; `unknown`/legibility < 0.4 → one `CANNOT_MATCH` with photo evidence.
  - `cost_usd = in_tok*4/1e6 + out_tok*20/1e6`; `latency_ms` wall clock; `check_id` = uuid4 hex[:12].

- [ ] **Step 1: Failing tests** (all via `FakeExtractor`, tmp ledger):
  - `test_room_tag_plus_plate_wrong_location` (two images: room tag `L3-PR-02` + CH-2 plate) → verdict `WRONG_LOCATION`, action `HOLD_TAG`.
  - `test_split_delivery_across_two_checks` (slip 4 then slip 2) → first `SHORT` + `SHORTAGE_CLAIM`, second `MATCH`.
  - `test_unreadable_photo_cannot_match` (`unknown.json`, Review Focus 5) → single `CANNOT_MATCH`, no exception.
  - `test_repeat_photo_uses_cache` (counting fake; second call → extractor not called).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Paid smoke test (ask user first):** `uv run python -m plumbline.core data/project_alpha <rendered CH-2 plate png>` with `ANTHROPIC_API_KEY` set → prints `CheckResult` JSON; record cost and latency.

---

### Task 7: Label renderer (dataset)

**Files:** Create `scripts/render_labels.py`, `tests/test_render.py`

**Interfaces:**
- `render_nameplate(sched_row: dict, po_row: dict, out: Path, override: dict|None=None) -> Path` — Pillow, metal-plate style, prints manufacturer, model, serial (synthetic), tag, voltage, capacity. `override` lets a case swap a value (low capacity, wrong model) for seeded errors.
- `render_slip(po_id: str, lines: list[tuple[dict,int]], out: Path) -> Path`; `render_room_tag(room: dict, out: Path) -> Path`
- `degrade(img: Path, out: Path, seed: int) -> Path` — rotate ±8°, blur r≤1.5, JPEG q 40–70, brightness 0.6–1.2.
- CLI: `uv run python scripts/render_labels.py data/project_alpha out/alpha` writes all plates/slips/tags + 2 degraded variants each.

- [ ] **Step 1: Failing test:** `test_render_nameplate_writes_png` (file exists, size > 300×200); `test_degrade_deterministic_by_seed`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5 (user, offline):** print ~15 Alpha labels, photograph on phone in plant-room-like light; drop into `data/project_alpha/photos/`. No people in frame.

---

### Task 8: MCP server

**Files:** Create `plumbline/mcp_server.py`, `tests/test_mcp.py`

**Interfaces:**
- FastMCP app `plumbline`; env `PLUMBLINE_PROJECT` (default `data/project_alpha`), `PLUMBLINE_LEDGER` (default `plumbline.db`).
- Tools (all return `CheckResult` / pydantic JSON):
  - `check_photos(image_paths: list[str], room_id: str | None = None) -> CheckResult`
  - `ledger_status(po_id: str) -> list[dict]` → `[{po_ref, tag, ordered, received, status}]`
  - `list_open_flags() -> list[ItemVerdict]` (latest non-MATCH per tag from stored checks; store `CheckResult` JSON in a `checks` table added to `Ledger`)
- Tool docstrings state inputs, outputs, and that actions are drafts requiring human approval.
- Entry: `uv run plumbline-mcp` (stdio) via `[project.scripts]`.

- [ ] **Step 1: Failing test:** `test_tools_registered` (list tools → the three names); `test_check_photos_tool_with_fake` (monkeypatch extractor to `FakeExtractor`, call tool function → JSON validates as `CheckResult`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** `uv run mcp dev plumbline/mcp_server.py` → Inspector lists 3 tools; call `ledger_status("PO-4471")` → JSON.

---

### Task 9: Held-out eval + README

**Files:** Create `eval/cases_beta.jsonl`, `eval/run.py`, `README.md`

**Interfaces:**
- Case line: `{"id","images":[paths],"room_id":str|null,"expected":[{"tag":str|null,"codes":[Code,...]}]}`; ≈ 30 cases on Project Beta rendered+degraded images (and phone photos if taken): clean matches, wrong room, short, over, not approved, spec deviation, unreadable, not-on-PO, ambiguous duplicate.
- `run.py --project data/project_beta --cases eval/cases_beta.jsonl [--model claude-opus-5-5]` → fresh temp ledger per case; prints per-code precision / recall, **false-MATCH count** (the dangerous error: real problem called fine), CANNOT_MATCH rate, mean/p90 latency, mean cost; writes `eval/results_<model>.json`.

- [ ] **Step 1: Failing test:** `tests/test_eval_scoring.py::test_scores` on a tiny in-memory case list with known predictions (precision/recall math, false-MATCH counted).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement scoring + runner. **Step 4:** Run → PASS.
- [ ] **Step 5 (ask user before spending):** `uv run python eval/run.py ...` → paste table into README.
- [ ] **Step 6:** README: what it does, one-command setup (`uv sync`, set key, `uv run plumbline-mcp`), Claude Code / Amber MCP config snippet, tools + JSON example, model + cost + latency from eval, data provenance, limits.

---

## Verification (whole plan)

- `uv run pytest -v` → all green, no network.
- Eval table present in README with false-MATCH count stated honestly.
- MCP Inspector call on a never-seen Beta photo returns verdict whose every evidence ref resolves to a real CSV row.
- Restart MCP server → `ledger_status` unchanged; resubmitting same photo → no double count.
- Then: `/ponytail-review` on the change; next plan = phone UI.
