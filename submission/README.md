# Submission package: Kaya AI Grand Challenge 2026

Everything needed to publish the repository and fill in the Round 1 form. Nothing here has been published or submitted; each step marked **(owner)** needs you.

## Files

| File | What it is | Status |
|---|---|---|
| `Plumbline_Kaya_AI_Grand_Challenge_2026.pptx` | 9-slide pitch deck, editable, with speaker notes | built 2026-12-03; every slide checked in PowerPoint for clipping and overflow |
| `Plumbline_Kaya_AI_Grand_Challenge_2026.pdf` | same deck as PDF, exported by PowerPoint with fonts embedded | built 2026-12-03 |
| Demo video | ≤ 5 minutes, recorded from [`../docs/demo.md`](../docs/demo.md) | **(owner)** record and upload |

## GitHub repository

| Setting | Current | Proposed |
|---|---|---|
| Name | `plumbline` | keep |
| Visibility | private | **(owner)** make public before submitting |
| Description | "Site-to-system check agent for construction: photo of nameplate or packing slip -> cited verdict vs PO, submittal, spec and drawing. MCP server." | "Construction-site verification agent: checks site photos against purchase orders, submittals, drawing schedule and spec, returns cited PASS/HOLD/REVIEW verdicts. MCP server + phone app." |
| Topics | none | `construction`, `mcp`, `model-context-protocol`, `ai-agent`, `computer-vision`, `procurement`, `data-center`, `kaya-ai` |
| License | MIT (`LICENSE`, added 2026-12-03) | keep |
| Homepage | empty | the demo video link, once uploaded |

The commands to apply the description and topics are below. Do not run them until you have approved them:

```bash
gh repo edit KD-kaustubh/plumbline --description "Construction-site verification agent: checks site photos against purchase orders, submittals, drawing schedule and spec, returns cited PASS/HOLD/REVIEW verdicts. MCP server + phone app."
gh repo edit KD-kaustubh/plumbline --add-topic construction,mcp,model-context-protocol,ai-agent,computer-vision,procurement,data-center,kaya-ai
gh repo edit KD-kaustubh/plumbline --visibility public --accept-visibility-change-consequences   # only when you decide
```

## Before making the repository public

- [x] No secrets in any tracked file or in git history (scanned 2026-12-02).
- [x] `.env`, `*.db`, browser profiles (`.taste-skill/`), `web/.impeccable/`, `out/`, `eval/beta_images/`, `web/dist/`, `node_modules/` are ignored.
- [x] The personal email has been removed from `pyproject.toml`.
- [ ] **(owner)** Git commit metadata: older commits list your personal email as author; new commits in this repo use your GitHub noreply address. See "Commit email" below.
- [x] Images: `test_photos/` are synthetic renders (fictional makers, no people, no metadata); `eval/real_photos/` are openly licensed Wikimedia Commons photos credited in `credits.json`.
- [x] README limits match the code: CSV records (no PDF reading), uncalibrated confidence, approximate photo box, remote MCP tested on one machine only.
- [x] Setup verified from a fresh clone (2026-12-02).

### Commit email

All commits so far use the same personal email as the author. Options:

1. **Keep it.** Simplest. The address is visible to anyone who clones the repo or reads the commit pages.
2. **Hide it from future commits.** In GitHub settings → Emails, turn on "Keep my email addresses private", copy your `…@users.noreply.github.com` address, and run `git config user.email <that address>` in this repo. Earlier commits keep the old email.
3. **Rewrite the history.** Replace the email in every commit (for example with `git filter-repo --mailmap`), then force-push. This rewrites published history: every commit hash changes. Do it only before anyone else depends on the repo, and only with a backup.

## Kaya submission form

| Field | Value |
|---|---|
| Track | Track 02: Contextual Intelligence |
| Problem chosen | Verifying that equipment observed on a construction site is the correct item, in the correct location, and compliant with procurement and project records |
| Division | Student |
| Project name | Plumbline |
| Repository | `https://github.com/KD-kaustubh/plumbline` (public once you change visibility) |
| Demo video | **(owner)** link after upload |
| Pitch deck | `submission/Plumbline_Kaya_AI_Grand_Challenge_2026.pptx` (or its PDF) |
| Team members and affiliations | **(owner)** names and college, exactly as they should appear |

**Description (about 100 words):**

Plumbline is a construction-site verification agent that connects physical evidence from site photographs with structured procurement and project records. A phone photo of a nameplate, packing slip or room sign is transcribed by a vision model that never sees the records. Deterministic rules then check it against the PO lines, drawing equipment schedule, latest submittal and spec clauses, and return PASS, HOLD (with the reason) or REVIEW. Every finding cites the record row and photo region it came from. Uncertain items go to a person, and next steps are drafts that need approval. Amber can call Plumbline over MCP (six typed tools, stdio or authenticated HTTP).

**Models and cost:** `gpt-4.1-mini` through AI Pipe (measured), Groq `qwen/qwen3.8-27b` as fallback. About 8 s and $0.0026 per real photo.

**Evaluation (measured, separate sets):**
- **Real photos (14 cases):** 14/14 right, 0 false passes.
- **Held-out synthetic labels (35 cases):** 34/35, 0 false passes. The one miss was a provider timeout, not a wrong verdict.

## Deck notes

- Titles use Bahnschrift, which ships with Windows 10 and 11. The PDF embeds it; opening the PPTX on a Mac substitutes a sans-serif face, so send the PDF when in doubt.
- All screenshots are from the real app and real checks (served from the ledger cache); nothing was staged.
