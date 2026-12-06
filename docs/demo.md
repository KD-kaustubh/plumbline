# Demo: five-minute presenter script

One story, end to end:
- a chiller has been delivered to the wrong floor;
- a drive's submittal was sent back for revision;
- a plate that matches nothing goes to a person.

Everything runs on the laptop at `http://127.0.0.1:8000`. No public link is needed.

All photos are synthetic labels from `test_photos/` (fictional makers, no people). The project records are the CSV tables in `data/project_alpha`. Say so on screen: Plumbline does not read drawing or spec PDFs.

## Before recording (about 15 minutes)

1. **Keys.** `.env` has `PLUMBLINE_PROVIDER=aipipe` and `AIPIPE_API_KEY` (or the older `AIPIPE_TOKEN`). Optional: `AIPIPE_API_KEY_SECONDARY` and `GROQ_API_KEY` as fallbacks. About $0.01 covers the whole demo. Never open `.env` on screen.
2. **Build the app:** `cd web; npm run build; cd ..`
3. **Start the server with a clean ledger,** so History shows only the demo:
   - PowerShell: `$env:PLUMBLINE_LEDGER="demo.db"; uv run --env-file .env plumbline-web`
   - Git Bash: `PLUMBLINE_LEDGER=demo.db uv run --env-file .env plumbline-web`
   - `demo.db` is gitignored. Delete it afterwards if you like.
4. **Dry run once.** Run all three checks below one time before recording. Each reading is then cached by photo, so the recorded run is instant, costs nothing and cannot fail on the network. The result's `calls[].cached` shows this; say so if asked.
5. **Claude Code.** Add Plumbline with the same ledger, so MCP sees the demo checks. Use absolute paths:
   ```
   claude mcp add plumbline -e PLUMBLINE_LEDGER=D:/GIT_HUB/KAYA/demo.db -- uv run --directory D:/GIT_HUB/KAYA --env-file D:/GIT_HUB/KAYA/.env plumbline-mcp
   ```
   Start a fresh Claude Code session in an empty folder and run `/mcp`. `plumbline` must show as connected. Clear the terminal so no earlier command or key is visible.
6. **Screen.**
   - Browser window about 1280×800, zoom 100%, one theme.
   - Bookmarks bar hidden, notifications off.
   - Tabs, in order:
     1. `http://127.0.0.1:8000/`;
     2. the GitHub README, scrolled to the evaluation table (or `docs/evaluation.md` locally).
7. **Photos.** Have these three in one folder for the file picker: `test_photos/01_CH-2_plate.png`, `test_photos/09_unknown_model_plate.png`, `test_photos/04_VFD-1_plate.png`.
8. **Recorder.** OBS, one display, microphone checked with a 10-second test clip.

## The script

Times are targets. Each "Say" line is short enough to read naturally.

### 0:00–0:25: The problem (tab 1, landing page `/`)
- **Do:** let the hero film play once. Don't scroll.
- **Say:** "On a data-centre build, hundreds of small checks happen every day. Is this the right unit, in the right room? Is it approved, and delivered in full? Today they're made from memory and phone calls. Each one that slips costs rework."

### 0:25–0:45: What Plumbline is (Dashboard)
- **Do:** click **Start a check**. The Dashboard opens. Point at the four numbers, then at **Needs attention**.
- **Say:** "Plumbline is a site verification agent. It joins what a phone photo shows with the project's purchase orders, submittal log, drawing schedule and spec. In this prototype, those records are CSV tables."

### 0:45–1:30: First inspection
- **Do:**
  1. Click the **Inspect** tab.
  2. In the room list, choose **L3-PR-02**.
  3. Click **Choose from gallery** and select `01_CH-2_plate.png` and `09_unknown_model_plate.png`.
  4. Click **Check 2 photos**. The plumb-bob loader appears, then the results.
- **Say, during the loader:** "The vision model only reads the photo into fields, each with its own confidence. It never sees our records, so it can't invent a match. Plain code then decides against the records."

### 1:30–2:20: HOLD and REVIEW, with evidence
- **Do:** point at the two results: **HOLD: Wrong room** for CH-2, and **REVIEW: Check by hand**. Click **Show evidence** on the HOLD, and scroll the sheet slowly: drawing row, photo region, confidence line, draft hold tag.
- **Say:** "Every statement cites its source. Drawing schedule M-401 puts CH-2 on level 4, and this photo was taken on level 3. Confidence is the reading score times the record match. It isn't a calibrated probability, and below 75 percent the item goes to a person. The hold tag is only a draft: a person approves it. Plumbline sends nothing itself."
- **Do:** close the sheet (✕ or Esc).
- **Say:** "The second plate isn't on any order, so Plumbline flags it for a person instead of guessing."

### 2:20–2:55: Right room, wrong paperwork
- **Do:**
  1. Click **New inspection**.
  2. Choose room **L4-PR-01**.
  3. Click **Choose from gallery**, then `04_VFD-1_plate.png`, then **Check 1 photo**.
  4. When **HOLD: Not approved** appears, click **Show evidence**.
- **Say:** "Right room this time, but the latest submittal for this drive is 'revise and resubmit'. So it's a hold, not a pass. The RFI draft cites the submittal revision and the photo."

### 2:55–3:55: MCP, the same checks from an agent (Claude Code window)
- **Do:** type these prompts, one at a time, and let each answer finish:
  1. `What tools does the Plumbline MCP server have?`
  2. `Show me the last three Plumbline checks and any open flags.`
  3. Optional, only if time allows: `Use Plumbline to check D:/GIT_HUB/KAYA/test_photos/01_CH-2_plate.png for room L3-PR-02.` (This photo was cached in the dry run, so it is instant.)
- **Say:** "This is how an agent such as Amber, Kaya's procurement agent, would use it. Plumbline is an MCP server with six typed tools. check_images takes photos as base64, and get_check and recent_checks read stored results back. The same JSON comes back every time, with the evidence and, for each call, the model, tokens and cost. For remote use it runs over Streamable HTTP behind a shared key. We've tested that on one machine, not yet between two."

### 3:55–4:25: History and Site board (browser)
- **Do:** click **History**, type `CH-2` in **Search inspections**, then choose the **HOLD** filter. Open one row. Then click **Site board**.
- **Say:** "Every check is stored in a local ledger. Split deliveries add up across days, and the same slip photo is never counted twice."

### 4:25–5:00: Results and limits (tab 2, evaluation table)
- **Do:** point at the real-photo row, then at the synthetic row.
- **Say:** "On 14 real public nameplate photos it got 14 of 14 right, with no false passes, at about 8 seconds and a quarter of a cent each. On 35 held-out synthetic labels it got 34 of 35, again with no false passes. The one miss was a provider timeout. We report the two sets separately. The limits: records come in as tables, not PDFs; confidence isn't calibrated yet; and the photo region is approximate. Plumbline flags; it never guesses."

## If something fails while recording

| Problem | What to do |
|---|---|
| A model provider is down, rate-limited or out of quota | Photos from the dry run are cached and still work. Without the cache, Plumbline tries AI Pipe account 1, then account 2, then Groq (Groq takes about 45 s). If every provider fails, the app shows "Could not reach the model service" and stores nothing. Say: "It fails safe; it never reports a pass it didn't check." Then move on to History. |
| The model is slow on a new photo | Keep talking over the loader, or cut the wait in editing. Results arrive when the model answers (about 5–8 s, or about 45 s on Groq). |
| The app shows the **Access key** screen | `PLUMBLINE_API_KEY` is set in `.env`. Type it off camera, or record in laptop-only mode without it. |
| An MCP tool errors, or Claude Code can't see `plumbline` | Show `docs/example-result.json` and the History screen. The same JSON is behind both. Re-add the server after recording, not live. |
| Something goes badly wrong | Stop, and record that section again. The checks are cached, so a retake costs nothing. |

## After recording

- [ ] The video is at most 5:00 long, and the audio is clear.
- [ ] No API key, token, `.env` content or email address is visible in any frame, including terminal history and the Claude Code window.
- [ ] Every number in the narration matches `docs/evaluation.md`.
- [ ] Stop the server (Ctrl+C). Delete `demo.db` if you don't need it.
- [ ] Upload the video, unlisted or as the challenge requires. Open the link in a private window to check that it plays, then put it in the submission form.
