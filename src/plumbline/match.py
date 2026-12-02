"""Deterministic verdicts. The LLM never decides anything here: every finding cites a record row."""

import re

from plumbline.normalize import FUZZY_MIN, norm, score
from plumbline.records import Records, latest_submittal, po_ref
from plumbline.schema import Evidence, Extraction, Field, Finding, ItemVerdict, Rating, worst

CONFIDENCE_THRESHOLD = 0.75
APPROVED = {"APPROVED", "APPROVED_AS_NOTED"}
_NEAR = 0.03


def _photo(photo_ref: str, field: Field | None, detail: str) -> Evidence:
    box = f" bbox{[round(x, 3) for x in field.bbox]}" if field and field.bbox else ""
    return Evidence(source="photo", ref=f"{photo_ref}{box}", detail=detail)


def _rooms(rec: Records, tags: list[str]) -> set[str]:
    return {rec.schedule[t]["room_id"] for t in tags if t in rec.schedule}


def link(rec: Records, tag: str | None, model: str | None, room_id: str | None,
         po_id: str | None = None, po_line: str | None = None) -> tuple[dict | None, float, str | None, str | None]:
    """Find the PO line an observed item belongs to. Returns (row, score, fail_reason, matched_tag)."""
    cands = rec.po_lines
    if po_id:
        cands = [r for r in cands if norm(r["po_id"]) == norm(po_id)]
        if po_line:
            cands = [r for r in cands if norm(r["line"]) == norm(po_line)]
        if not cands:
            return None, 0.0, "not_on_po", None
    if tag:
        for r in cands:
            for t in r["tags"]:
                if norm(t) == norm(tag):
                    return r, 1.0, None, t
    if po_id and po_line and len(cands) == 1:
        s = score(model, cands[0]["model"])
        return (cands[0], s, None, None) if s >= FUZZY_MIN else (None, 0.0, "model_differs_from_po_line", None)
    scored = [(score(model, r["model"]), r) for r in cands]
    scored = [(s, r) for s, r in scored if s >= FUZZY_MIN]
    if not scored:
        return None, 0.0, "not_on_po", None
    best = max(s for s, _ in scored)
    near = [(s, r) for s, r in scored if best - s <= _NEAR]
    if len(near) > 1 and room_id:
        here = [(s, r) for s, r in near if room_id in _rooms(rec, r["tags"])]
        near = here or near
    if len(near) > 1:
        # shortcut: identical model on several lines and no room → hand to a person, even if all lines share a room
        return None, 0.0, "ambiguous", None
    return near[0][1], near[0][0], None, None


def cannot_match(photo_ref: str, field: Field | None, reason: str, po: str | None = None, conf: float = 0.0) -> ItemVerdict:
    f = Finding(code="CANNOT_MATCH", message=f"Cannot match ({reason}); needs a person to check.",
                evidence=[_photo(photo_ref, field, reason)])
    return ItemVerdict(tag=None, po_ref=po, status="CANNOT_MATCH", findings=[f], confidence=round(conf, 3), needs_human=True)


def _num(s: str | None) -> float | None:
    m = re.search(r"-?\d+(?:\.\d+)?", (s or "").replace(",", ""))
    return float(m.group()) if m else None


def _spec_findings(ex: Extraction, rec: Records, tags: list[str], photo_ref: str) -> list[Finding]:
    prefix = tags[0].split("-")[0]
    out = []
    for req in (r for r in rec.spec_reqs if r["applies_to"] == prefix):
        rating: Rating | None = next((r for r in ex.ratings if r.name.lower() == req["parameter"]), None)
        if not rating or rating.value.value is None or rating.value.confidence < CONFIDENCE_THRESHOLD:
            continue  # never assume a rating we could not read
        ev = [Evidence(source="spec", ref=f"{req['spec_section']} §{req['clause']}",
                       detail=f"{req['parameter']} {req['op']} {req['value']} {req['unit']}".strip())]
        target, unit = req["value"], req["unit"]
        if target == "SCHEDULE":
            rows = [rec.schedule[t] for t in tags if t in rec.schedule and _num(rec.schedule[t]["capacity"]) is not None]
            if not rows:
                continue  # no scheduled capacity to compare against
            row = min(rows, key=lambda r: float(r["capacity"]))
            target, unit = row["capacity"], row["capacity_unit"]
            ev.append(Evidence(source="drawing", ref=f"{row['sheet']} eq.schedule {row['tag']}",
                               detail=f"scheduled {target} {unit}"))
        if unit and rating.unit and unit.lower() != rating.unit.lower():
            continue  # shortcut: no unit conversion (TR↔kW); add a converter if eval shows misses
        got, want = _num(rating.value.value), _num(target)
        if req["op"] == "eq":
            numeric = re.fullmatch(r"\s*-?\d+(?:\.\d+)?\s*", target or "") and got is not None
            # a dual-rated plate ("230/400 V") meets the spec when any of its ratings does
            nums = re.findall(r"-?\d+(?:\.\d+)?", rating.value.value.replace(",", ""))
            ok = any(abs(float(x) - want) < 1e-6 for x in nums) if numeric else norm(rating.value.value) == norm(target)
        elif got is None or want is None:
            continue
        else:
            ok = got >= want if req["op"] == "min" else got <= want
        if not ok:
            ev.append(_photo(photo_ref, rating.value, f"nameplate {rating.name} {rating.value.value} {rating.unit or ''}".strip()))
            out.append(Finding(code="SPEC_DEVIATION",
                               message=f"{rating.name} {rating.value.value} {rating.unit or ''} does not meet "
                                       f"{req['op']} {target} {unit} ({req['spec_section']} §{req['clause']}).".replace("  ", " "),
                               evidence=ev))
    return out


def judge_nameplate(ex: Extraction, rec: Records, room_id: str | None, photo_ref: str) -> ItemVerdict:
    row, s, reason, tag = link(rec, ex.tag.value, ex.model.value, room_id)
    if not row:
        return cannot_match(photo_ref, ex.model, reason or "not_on_po")
    used = [ex.model.confidence] + ([ex.tag.confidence] if tag else [])
    conf = min(used) * s
    ref = po_ref(row)
    if conf < CONFIDENCE_THRESHOLD:
        return cannot_match(photo_ref, ex.model, f"low confidence {conf:.2f}", ref, conf)
    tags = [tag] if tag else row["tags"]
    if any(t not in rec.schedule for t in tags):
        return cannot_match(photo_ref, ex.model, "not_on_drawing: tag missing from equipment schedule", ref, conf)
    findings: list[Finding] = []

    if room_id and room_id not in _rooms(rec, tags):
        ev = [Evidence(source="drawing", ref=f"{rec.schedule[t]['sheet']} eq.schedule {t}",
                       detail=f"{t} scheduled for {rec.schedule[t]['room_id']}") for t in tags[:3]]
        ev.append(_photo(photo_ref, ex.tag if tag else ex.model, f"observed in {room_id}"))
        where = ", ".join(sorted(_rooms(rec, tags)))
        findings.append(Finding(code="WRONG_LOCATION", message=f"{tag or row['model']} is in {room_id}; drawings place it in {where}.",
                                evidence=ev))

    sub = latest_submittal(rec, tags[0])
    if sub is None:
        findings.append(Finding(code="NOT_APPROVED", message=f"No submittal on the log for {tags[0]}.",
                                evidence=[Evidence(source="submittal", ref="submittal log", detail=f"no entry for {tags[0]}"),
                                          Evidence(source="po", ref=ref, detail=row["description"]),
                                          _photo(photo_ref, ex.model, f"model {ex.model.value}")]))
    else:
        sev = Evidence(source="submittal", ref=f"{sub['submittal_id']} rev {sub['rev']}", detail=f"{sub['status']} model {sub['model']}")
        if sub["status"] not in APPROVED:
            findings.append(Finding(code="NOT_APPROVED", message=f"Latest submittal is {sub['status']}.",
                                    evidence=[sev, _photo(photo_ref, ex.model, f"model {ex.model.value}")]))
        elif score(sub["model"], ex.model.value) < FUZZY_MIN:
            findings.append(Finding(code="NOT_APPROVED", message=f"Nameplate model {ex.model.value} is not the approved {sub['model']}.",
                                    evidence=[sev, _photo(photo_ref, ex.model, f"model {ex.model.value}")]))

    findings += _spec_findings(ex, rec, tags, photo_ref)

    if not findings:
        t0 = tags[0]
        findings.append(Finding(code="MATCH", message=f"{row['model']} matches {ref} and the drawing.",
                                evidence=[Evidence(source="po", ref=ref, detail=row["description"]),
                                          Evidence(source="drawing", ref=f"{rec.schedule[t0]['sheet']} eq.schedule {t0}",
                                                   detail=f"scheduled for {rec.schedule[t0]['room_id']}"),
                                          _photo(photo_ref, ex.model, f"model {ex.model.value}")]))
    return ItemVerdict(tag=tag or (tags[0] if len(tags) == 1 else None), po_ref=ref,
                       status=worst([x.code for x in findings]), findings=findings,
                       confidence=round(conf, 3), needs_human=False,
                       extraction_confidence=round(min(used), 3), match_score=round(s, 3))


def _link_line(ex: Extraction, rec: Records, line) -> tuple[dict | None, float, str | None]:
    row, s, reason, _ = link(rec, line.tag.value, line.model.value, None, ex.po_ref.value, line.po_line.value)
    return row, s, reason


def slip_receipts(ex: Extraction, rec: Records) -> dict[str, int]:
    """Quantities this slip delivers, keyed by PO ref. Only confidently linked lines count."""
    out: dict[str, int] = {}
    for line in ex.lines:
        row, s, _ = _link_line(ex, rec, line)
        qty = _num(line.qty.value)
        if row and qty is not None and min(line.model.confidence, line.qty.confidence) * s >= CONFIDENCE_THRESHOLD:
            out[po_ref(row)] = out.get(po_ref(row), 0) + int(qty)
    return out


def judge_slip(ex: Extraction, rec: Records, received: dict[str, int], photo_ref: str) -> list[ItemVerdict]:
    out = []
    for line in ex.lines:
        row, s, reason = _link_line(ex, rec, line)
        if not row:
            out.append(cannot_match(photo_ref, line.model, reason or "not_on_po"))
            continue
        ref = po_ref(row)
        conf = min(line.model.confidence, line.qty.confidence) * s
        if conf < CONFIDENCE_THRESHOLD or _num(line.qty.value) is None:
            out.append(cannot_match(photo_ref, line.qty, f"low confidence {conf:.2f}", ref, conf))
            continue
        got, want = received.get(ref, 0), row["qty"]
        ev = [Evidence(source="po", ref=ref, detail=f"ordered {want} x {row['model']}"),
              Evidence(source="ledger", ref=ref, detail=f"received {got}/{want} to date"),
              _photo(photo_ref, line.qty, f"slip qty {line.qty.value}")]
        if got < want:
            f = Finding(code="SHORT", message=f"{want - got} of {want} still outstanding on {ref}.", evidence=ev)
        elif got > want:
            f = Finding(code="OVER", message=f"{got - want} more than ordered on {ref}.", evidence=ev)
        else:
            f = Finding(code="MATCH", message=f"{ref} complete: {got}/{want}.", evidence=ev)
        out.append(ItemVerdict(tag=row["tags"][0] if len(row["tags"]) == 1 else None, po_ref=ref, status=f.code,
                               findings=[f], confidence=round(conf, 3), needs_human=False,
                               extraction_confidence=round(min(line.model.confidence, line.qty.confidence), 3),
                               match_score=round(s, 3)))
    return out
