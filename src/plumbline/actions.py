"""Draft next actions from verdicts. Plain templates, no LLM; every draft needs a person's approval."""

from plumbline.records import Records, po_ref
from plumbline.schema import ActionDraft, ItemVerdict


def _refs(findings) -> list[str]:
    return list(dict.fromkeys(f"{e.source}:{e.ref}" for f in findings for e in f.evidence))


def draft_actions(verdicts: list[ItemVerdict], rec: Records) -> list[ActionDraft]:
    rows = {po_ref(r): r for r in rec.po_lines}
    out: list[ActionDraft] = []
    for v in verdicts:
        name = v.tag or v.po_ref or "item"
        by = {f.code: f for f in v.findings}
        if "WRONG_LOCATION" in by:
            f = by["WRONG_LOCATION"]
            out.append(ActionDraft(kind="HOLD_TAG", title=f"HOLD {name}: wrong location",
                                   body=f"{f.message} Do not install. Confirm the destination on the drawing before moving it.",
                                   refs=_refs([f])))
        if "SHORT" in by and v.po_ref in rows:
            f, row = by["SHORT"], rows[v.po_ref]
            out.append(ActionDraft(kind="SHORTAGE_CLAIM", title=f"Shortage on {v.po_ref}",
                                   body=f"{f.message} Note the shortage on the delivery record and raise it with {row['manufacturer']}.",
                                   refs=_refs([f])))
            out.append(ActionDraft(kind="BACKORDER_REQUEST", title=f"Back-order {v.po_ref} ({row['model']})",
                                   body=f"Ask {row['manufacturer']} for a confirmed ship date for the outstanding quantity. "
                                        f"Need-by date on the PO: {row['need_by']}.",
                                   refs=_refs([f])))
        issues = [by[c] for c in ("NOT_APPROVED", "SPEC_DEVIATION") if c in by]
        if issues:
            out.append(ActionDraft(kind="RFI", title=f"RFI {name}: " + " / ".join(f.code.lower().replace("_", " ") for f in issues),
                                   body=" ".join(f.message for f in issues) + " Confirm with the engineer before installation.",
                                   refs=_refs(issues)))
    return out
