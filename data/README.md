# Data provenance

All project data here is **synthetic**, written by the Plumbline author for this hackathon. No client or confidential data is used.

- **Manufacturers and model numbers are fictional** (Arcton Thermal, Halvard Air, Kestrel Electric, Veltric Power, etc.). They are not real products. This keeps the dataset from making claims about real equipment we have not checked.
- Spec section numbers follow the public CSI MasterFormat numbering (e.g. 23 64 16 Centrifugal Water Chillers, 26 24 13 Switchboards). Clause text and requirement values are our own.
- Equipment types, capacities and room layouts are modelled on a typical two-hall colocation data centre (Project Alpha) and a small edge data centre (Project Beta).
- Photos are labels we render (`scripts/render_labels.py`), print and photograph ourselves. No people appear in any image.

## Projects

| Project | Use | Notes |
|---|---|---|
| `project_alpha` | development: prompts, fixtures, tests | 20 PO lines, 58 tagged items, 10 rooms |
| `project_beta` | **held out** for evaluation only | different tags, rooms, makers; not used while tuning |

## Files (both projects)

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
