# Data provenance

No client or confidential data is used anywhere in this repository. There are two kinds of data:

- **Synthetic project records** (all three projects): purchase orders, submittal logs, drawing equipment schedules, spec requirements and room lists, written by the Plumbline author as CSV files.
- **Images**: synthetic labels rendered in code (Projects Alpha and Beta) and openly licensed public photographs (Project Gamma).

## What the records are, and what they are not

Plumbline reads project records from **structured CSV files**. It does **not** read drawing PDFs, spec PDFs or submittal documents. A "drawing" reference such as `M-401 eq.schedule CH-2` is a row in `schedule.csv` that stands for the equipment schedule on sheet M-401. A "spec" reference such as `23 64 16 §2.3.B` is a row in `spec_reqs.csv`. In a real deployment these tables would come from the project's procurement and document systems (for example through Amber), not from Plumbline reading the documents itself.

## Projects

| Project | Use | Records | Images |
|---|---|---|---|
| `project_alpha` | development: prompts, fixtures, unit tests | 20 PO lines, 58 tagged items, 10 rooms. Manufacturers and model numbers are **fictional** (Arcton Thermal, Halvard Air, Kestrel Electric, Veltric Power, …) | rendered in code (`python -m plumbline.render`) |
| `project_beta` | **held out** for the synthetic evaluation; never used while tuning prompts or rules | different tags, rooms and fictional makers; modelled on a small edge data centre | rendered in code (`eval/build_beta.py`) |
| `project_gamma` | the real-photo evaluation | 5 PO lines written **around real equipment** seen in the public photos below: the manufacturer and model numbers are copied from those nameplates; quantities, tags, rooms, submittals and spec values are invented | 13 public photographs in `eval/real_photos/` |

Spec section numbers follow the public CSI MasterFormat numbering (e.g. 23 64 16 Centrifugal Water Chillers, 26 24 13 Switchboards). Clause text and requirement values are our own.

## How the images were made

**Synthetic labels (Alpha, Beta).** `src/plumbline/render.py` draws nameplates, packing slips and room signs from the CSV rows with Pillow. `degrade()` then makes a harder copy of each: a random tilt of up to ±8°, Gaussian blur up to 1.5 px, brightness between 0.6× and 1.2×, and JPEG quality 40–70. `eval/build_beta.py` builds the 35 Beta cases this way (18 scenarios, 17 of them also degraded; the "photo of nothing" is random noise). These images were **not** printed and photographed; they are rendered and degraded in code. Labels can be printed from `python -m plumbline.render data/project_alpha out/alpha` for a hand-held demo.

**Real photographs (Gamma).** 13 nameplate photos from Wikimedia Commons, each openly licensed (CC BY, CC BY-SA or public domain). The title, author, licence and source URL of every photo are in [`eval/real_photos/credits.json`](../eval/real_photos/credits.json). They include worn, rusted, embossed and non-English plates (motors, generators, transformers, a chiller, an EV charger cabinet). No people appear in any image. 14 cases use them (one photo is used twice: right room and wrong room).

## Files (every project)

| File | Stands for | Columns |
|---|---|---|
| `pos.csv` | purchase order lines | `po_id,line,tags,description,manufacturer,model,qty,unit,spec_section,need_by` (`tags` is `;`-separated; `qty` = number of tags) |
| `submittals.csv` | submittal log | `submittal_id,rev,spec_section,tags,manufacturer,model,status,date` |
| `schedule.csv` | drawing equipment schedule | `tag,sheet,room_id,level,manufacturer,model,voltage,capacity,capacity_unit` |
| `spec_reqs.csv` | spec requirements | `spec_section,clause,applies_to,parameter,op,value,unit` (`value=SCHEDULE` means "at least the scheduled capacity for that tag") |
| `rooms.csv` | room list | `room_id,level,name` |

## Seeded traps (Alpha)

- CH-1/2 (900 TR, level 4) and CH-3/4 (640 TR, level 3) are different models: a 900 TR unit in the level 3 plant room is a wrong-location error.
- CRAH-1..4 and CRAH-5..8 are the same model on two PO lines in different data halls (ambiguous without a room).
- CRAH-1..4 submittal: rev 1 REJECTED, rev 2 APPROVED (latest revision wins).
- VFDs REVISE_RESUBMIT, panelboards PENDING, fuel tank has no submittal.
