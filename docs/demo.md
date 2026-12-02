# Demo: five-minute script

One story, end to end:
- a chiller has been delivered to the wrong floor;
- a drive's submittal was sent back for revision;
- a plate that matches nothing goes to a person.

Everything runs on the laptop at `http://127.0.0.1:8000`. No public link is needed.

All photos are synthetic labels from `test_photos/` (fictional makers, no people). The project records are the CSV tables in `data/project_alpha`. Say so on screen: Plumbline does not read drawing or spec PDFs.

## Before recording

- [ ] `.env` has `PLUMBLINE_PROVIDER=aipipe` and a working `AIPIPE_TOKEN`. Check the quota: about $0.01 covers the whole demo.
- [ ] Build the app: `cd web && npm run build && cd ..`
- [ ] Start a clean ledger, so History shows only the demo:
  - Git Bash: `PLUMBLINE_LEDGER=demo.db uv run --env-file .env plumbline-web`
  - `demo.db` is gitignored; delete it afterwards if you like.
- [ ] **Dry run once.** Run every check below one time before recording. The readings are then cached by photo, so the recorded run is instant, costs nothing, and cannot fail on the network. The result's `calls[].cached` shows this; say it if asked.
- [ ] Claude Code (or another MCP client) has Plumbline added. Use the same ledger so MCP sees the demo checks:
  `claude mcp add plumbline -e PLUMBLINE_LEDGER=demo.db -- uv run --directory <repo> --env-file .env plumbline-mcp`
- [ ] Browser window about 1280×800, one theme chosen, zoom 100%, bookmarks bar hidden, notifications off.
- [ ] Have the three photos ready in a folder: `01_CH-2_plate.png`, `09_unknown_model_plate.png`, `04_VFD-1_plate.png`.
- [ ] Open the README evaluation table in a second tab.

## The sequence

| Time | Screen | Action | What to say |
|---|---|---|---|
| 0:00–0:25 | Landing page `/` | Let the hero film play once. | "On a data-centre build, hundreds of small checks happen every day: is this the right unit, in the right room, approved, delivered in full? They're made from memory and phone calls. Each one that slips costs rework." |
| 0:25–0:45 | Click **Start a check** → Dashboard | Point at the four numbers and *Needs attention*. | "Plumbline is a site verification agent. It joins what a phone photo shows with the project's purchase orders, submittal log, drawing schedule and spec. Here those records are CSV tables." |
| 0:45–1:30 | **Inspect** tab | Pick room **L3-PR-02**. Add `01_CH-2_plate.png` and `09_unknown_model_plate.png`. Press **Check**. The plumb-bob loader appears, then the results. | "The vision model only reads the photo into fields, each with its own confidence. It never sees our records, so it can't invent a match. Plain code then decides against the records." |
| 1:30–2:20 | Results: **HOLD: Wrong room** (CH-2), **REVIEW: Check by hand** | Tap **Show evidence** on the HOLD. Scroll the sheet: drawing row, photo region, confidence line, draft hold tag. | "Every statement cites its source. The drawing schedule M-401 puts CH-2 on level 4, and this photo was taken on level 3. Confidence is the reading score times the record match. It isn't a calibrated probability, and below 75% the item goes to a person. The draft hold tag needs a person's approval; Plumbline sends nothing itself." Close the sheet. "The second plate isn't on any order, so Plumbline flags it instead of guessing." |
| 2:20–2:55 | **New inspection** | Room **L4-PR-01**, add `04_VFD-1_plate.png`, **Check** → **HOLD: Not approved**. Open evidence. | "Right room this time, but the latest submittal is *revise and resubmit*. The RFI draft cites the submittal revision and the photo." |
| 2:55–3:55 | Claude Code window | Ask: *"What tools does the Plumbline MCP server have?"* Then: *"Show me the last three Plumbline checks and the open flags."* Optionally: *"Check test_photos/01_CH-2_plate.png for room L4-PR-01."* | "This is how Amber, Kaya's procurement agent, would use it. Plumbline is an MCP server with six typed tools. `check_images` takes photos as base64, `get_check` and `recent_checks` read results back, and the same JSON comes out every time, with evidence and per-call model, tokens and cost. Remotely it runs over Streamable HTTP behind a shared key." |
| 3:55–4:25 | **History** → search `CH-2`, filter **HOLD**; then **Site board** | Open one history row. | "Every check is stored in a local ledger. Split deliveries add up across days, and the same slip photo is never counted twice." |
| 4:25–5:00 | README evaluation table | Point at the Gamma and Beta rows. | "On 14 real public nameplate photos: 14 of 14 right, with no false passes, about 8 seconds and a quarter of a cent each. The held-out synthetic set is shown separately. Limits: records come in as tables, not PDFs, and confidence isn't calibrated yet. Plumbline flags; it never guesses." |

## If something fails while recording

| Problem | What to do |
|---|---|
| The model provider is down or out of quota | Photos from the dry run are cached and still work. For a new photo, the app shows "Could not reach the model service": say that it fails safe, and go on to History. |
| The app shows the **Access key** screen | `PLUMBLINE_API_KEY` is set in `.env`. Type it once, or for the recording start without it (laptop-only mode). |
| An MCP tool errors | Show `docs/example-result.json` and the History screen. The same JSON is behind both. |
| The laptop is slow | Close other apps. The loader is decorative; results arrive when the model answers (about 5–8 s per new photo). |

## After recording

- [ ] The video is at most 5:00 long, and the audio is clear.
- [ ] No API key, token, `.env` content or email address is visible in any frame, including terminal history and the Claude Code window.
- [ ] Stop the server (Ctrl+C). Delete `demo.db` if you don't need it.
- [ ] Upload the video, unlisted or as the challenge requires, and note the link for the submission form.
- [ ] Every number in the narration matches `docs/evaluation.md`.
