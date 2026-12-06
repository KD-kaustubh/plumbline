# Submission checklist (Round 1, due 2026-12-06)

Statuses:
- **VERIFIED**: tested in this repository, with evidence named.
- **IMPLEMENTED, NOT VERIFIED**: built but not yet tested end to end.
- **PARTIALLY VERIFIED**: tested in part, with the untested part named.
- **PENDING**: needs the owner.
- **NOT IMPLEMENTED**: not built.

## Kaya requirements

| Requirement | Status | Evidence / gap |
|---|---|---|
| Track 02 problem stated | VERIFIED | README "The problem"; positioning line below |
| Structured output (JSON) | VERIFIED | `CheckResult` schema; MCP output schemas; `tests/test_mcp_protocol.py` |
| Callable by another agent over MCP (stdio) | VERIFIED | real `plumbline-mcp` process, all 6 tools (release probe 2026-12-02); protocol tests |
| Remote MCP (Streamable HTTP + key) | PARTIALLY VERIFIED | real `--http` server on one machine: missing/wrong key → 401, all tools work, paths refused. **Not tested between two machines.** |
| Sources for every answer | VERIFIED | every finding cites record rows and, for nameplates and slips, the photo region; `tests/test_traceability.py` |
| Confidence + human handoff | VERIFIED | 0.75 threshold, `needs_human`, `CANNOT_MATCH`; confidence is uncalibrated and documented as such |
| Never makes things up | VERIFIED on the measured sets | 0 false-MATCH on Gamma (14 real photos) and on Beta after the fix (35 synthetic cases, 2026-12-02) |
| No built-in answers; works on unseen input | VERIFIED | held-out Beta project and real-photo Gamma set |
| README + simple setup | VERIFIED | fresh clone on 2026-12-02: `uv sync`, 124 tests, `npm install && npm run build`, web and MCP start; a real inspection was not run from the clone (no provider credentials copied, by design) |
| Models, cost, response time | VERIFIED for `gpt-4.1-mini` | Claude cost estimated only; Groq cost unknown |
| No tracking or recording of real people | VERIFIED | no location or identity collection; synthetic and public nameplate images, no people |
| Data sources explained | VERIFIED | `data/README.md`, `eval/real_photos/credits.json` |
| Security for demos | VERIFIED (demo grade) | shared key, loopback default, tunnel/rebinding/CSRF guards, tests in `tests/test_boundary.py`; no accounts, rate limits or TLS |
| Reading drawing/spec PDFs | NOT IMPLEMENTED | records are CSV tables (stated everywhere) |
| Real-phone test | PENDING | owner, with `docs/phone-testing.md` |
| Demo video (≤ 5 min) | PENDING | owner, with `docs/demo.md` |
| Pitch deck (8–10 slides) | VERIFIED | 9 slides: `submission/Plumbline_Kaya_AI_Grand_Challenge_2026.pptx` and `.pdf`, every slide checked in PowerPoint (2026-12-03) |
| Public repository | PENDING | pushed to `KD-kaustubh/plumbline` (private); owner makes it public |
| Team names and affiliations | PENDING | owner, on the form |

## Before making the repository public

- [x] Review and commit the changes (pushed 2026-12-03).
- [x] Personal email removed from `pyproject.toml`. Older commits still list it as the author; that becomes public with the repo.
- [ ] Confirm `git status --ignored` still shows `.env`, `*.db`, `.taste-skill/`, `web/.taste-skill/`, `web/.impeccable/`, `out/` as ignored.
- [ ] Run `uv run pytest` and `cd web && npm run build` one last time.
- [ ] Rotate the AI Pipe key(s) (`AIPIPE_API_KEY` / `AIPIPE_TOKEN`, `AIPIPE_API_KEY_SECONDARY`) after the demo if it was ever shown on screen.

## Suggested submission text

**Track:** Track 02, Contextual Intelligence. **Division:** Student.

**Problem:** Is the equipment on site the right item, in the right place, approved, and delivered in full, according to the purchase orders, submittals, drawing schedule and spec?

**Description (≈100 words):**
Plumbline is a construction-site verification agent that connects physical evidence from site photographs with structured procurement and project records. A phone photo of a nameplate, packing slip or room sign is transcribed by a vision model that never sees the records. Deterministic rules then check it against the PO lines, drawing equipment schedule, latest submittal and spec clauses, and return PASS, HOLD (with the reason) or REVIEW. Every finding cites the record row and photo region it came from. Uncertain items go to a person, and next steps are drafts that need approval. Amber can call Plumbline over MCP (six typed tools, stdio or authenticated HTTP).

**Models:** `gpt-4.1-mini` through AI Pipe (measured), with Groq `qwen/qwen3.8-27b` as fallback. About 8 s and $0.0026 per real photo.
