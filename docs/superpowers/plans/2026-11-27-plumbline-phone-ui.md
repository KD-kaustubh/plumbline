# Plumbline Phone UI: design + build plan

**Goal:** one phone screen where a site engineer picks the room, takes photos, taps Check, and gets each verdict as a tag they can read in sunlight or a dark plant room, with every source shown.

**Spec:** `docs/superpowers/specs/2026-11-27-plumbline-design.md` (Architecture: `web/` single-screen mobile capture + evidence view)

## Design plan

**Who and where:** a project engineer or receiving lead, standing at a gate or in a plant room, one hand holding the phone, sometimes wearing gloves. Bright sun or dim light. They need the answer in one glance and the source in two.

**Memorable element: the verdict is a site tag.** On real sites, a HOLD tag is a punched card tied to the equipment. Each result renders as one:
- a punched hole at the top-left
- the status as a big condensed word (`HOLD: WRONG LOCATION`, `OK`, `SHORT 2`)
- the item code in monospace
- the evidence underneath as a list of sources

Flags are hi-vis yellow tags with black text, like the stickers the renderer prints on nameplates. A match is a plain aluminium tag. Everything else on the screen stays quiet.

### Palette (named tokens, light "daylight" / dark "plant room")

| Token | Light | Dark | Use |
|---|---|---|---|
| `--aluminium` | `#EEF0F1` | `#131517` | page background |
| `--plate` | `#FFFFFF` | `#1D2023` | panels, match tag |
| `--ink` | `#15181B` | `#ECEEEF` | text |
| `--ink-soft` | `#4A5157` | `#A9B0B6` | secondary text (AA on both) |
| `--hivis` | `#FFD400` | `#FFD400` | primary button, flag tags (black text on it) |
| `--ok` | `#1D7445` | `#4CC38A` | MATCH mark |
| `--stop` | `#B42318` | `#FF7A6B` | WRONG_LOCATION, OVER |
| `--hold` | `#8A5A00` | `#F2B84B` | NOT_APPROVED, SPEC_DEVIATION, SHORT |
| `--ask` | `#4B4F8C` | `#A6AAF0` | CANNOT_MATCH (needs a person) |

Status is never shown by colour alone: every tag has a Lucide icon and a word.

### Type

- **Barlow** (400/500/600) for all UI text. It was drawn from highway and industrial signage and stays legible at a distance and in glare.
- **Barlow Condensed** (700) for the status word on each tag. It is the same family, used only for the tag's status word.
- **IBM Plex Mono** (500) for codes where one character matters: model numbers, tags, PO refs and room ids. 0 vs O and 1 vs I must be distinguishable. This is a functional role, not decoration.
- Scale: 15 / 17 / 20 / 28 / 40 px. Body 17 px, line-height 1.45.

### Layout (375 px first, left-aligned, single column, max 560 px centred on wider screens)

```
Plumbline                 Project Alpha
Room  [ L3-PR-02 Level 3 Plant Room  v ]

[ (cam) Take photo                       ]   64px, hi-vis
  Choose from gallery
[thumb][thumb][+]          (x on each)

[ Check 2 photos ]                           ink button, 56px

o HOLD: WRONG LOCATION             (yellow tag)
  CH-2   ATC-0910-W   PO-4471#L1
  CH-2 is in L3-PR-02; drawings place it in L4-PR-01.
  (file) M-401 eq.schedule CH-2
  (cam)  IMG_f01a6ca4
  Confidence 95%
  Draft: HOLD CH-2: wrong location     [Copy]
```

### Principles

- One action per step: room, photos, check. Nothing else on screen until there are results.
- Motion only answers an action: the button press, the tags arriving (one 200 ms rise, opacity + transform), and Copy turning into "Copied". `prefers-reduced-motion` shows the final state.
- Errors say what to do: "No connection to the checker. Check the laptop is on the same Wi-Fi."
- Touch targets ≥ 48 px (gloves). Visible focus ring in `--ink` on yellow and `--hivis` on dark.

**Generic-default check:**
- Not cream + serif, not near-black + neon, not cards with soft shadows.
- The yellow comes from the subject (hi-vis tags), and the tag shape is the one bold element.
- The mono face is limited to record codes.

## Build

- `src/plumbline/web.py`: Starlette app, no new Python deps (starlette and uvicorn come with mcp; declared explicitly in pyproject). It reuses `mcp_server._ledger`, `_extractor` and `PROJECT`. Routes:
  - `GET /api/project`: `{name, rooms:[{room_id,name,level}]}`
  - `POST /api/check`: `{images:[{data(base64), media_type}], room_id}`. Returns `CheckResult` and calls `save_check`. Validates at most 6 images, each ≤ 10 MB decoded, with image media types only.
  - `GET /api/flags`: open flags
  - `/` and assets: serves `web/dist`
  - entry: `plumbline-web` runs uvicorn on 0.0.0.0:8000, so a phone on the same Wi-Fi can open it
- `web/`: Vite + React + TypeScript, with `lucide-react` and `motion`. The phone shrinks photos to a 1600 px longest side (JPEG 0.85) before upload to save tokens. Camera uses `<input type="file" accept="image/*" capture="environment">`, which works over plain http on a LAN.
- Tests:
  - `tests/test_web.py` (Starlette TestClient, FakeExtractor): project endpoint, check round trip, rejects >6 images and non-image types.
  - One vitest-free check: the UI is verified with screenshots at 375 px in light and dark.

**Tools:** frontend-design and ui-ux-pro-max (done), Watermelon MCP (skipped: one screen, the tag is custom), Chrome for screenshots, `/impeccable audit` at the end.
