"""One check: photos in, cited verdicts and draft actions out."""

import json
import sys
import time
import uuid
from pathlib import Path

from plumbline.actions import draft_actions
from plumbline.extract import Extractor, cost_usd, known_cost, sha256
from plumbline.ledger import Ledger
from plumbline.match import cannot_match, judge_nameplate, judge_slip, slip_receipts
from plumbline.normalize import norm
from plumbline.records import load_records
from plumbline.schema import CheckResult, ItemVerdict, ModelCall

MIN_LEGIBILITY = 0.4


def check_photos(images: list[tuple[bytes, str]], room_id: str | None, project_dir: Path,
                 ledger: Ledger, extractor: Extractor) -> CheckResult:
    t0 = time.perf_counter()
    rec = load_records(project_dir)
    cost, model = 0.0, extractor.model
    exs, calls = [], []
    for data, media_type in images:
        h = sha256(data)
        ex = ledger.cached_extraction(h)
        if ex is None:
            t_call = time.perf_counter()
            ex, usage = extractor(data, media_type)
            cost += cost_usd(usage)
            model = usage["model"]
            calls.append(ModelCall(
                photo=f"IMG_{h[:8]}", cached=False, provider=usage.get("provider", getattr(extractor, "provider", None)),
                requested_model=usage.get("requested_model", extractor.model), model=usage["model"],
                account=usage.get("account"), fallback_from=usage.get("fallback_from", []),
                fallback_reasons=usage.get("fallback_reasons", []), input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"), cost_usd=known_cost(usage),
                duration_ms=int((time.perf_counter() - t_call) * 1000), refused=bool(usage.get("refused"))))
            if usage.get("refused"):
                h = None  # do not cache a refusal: the same photo gets a fresh try next time
        else:
            calls.append(ModelCall(photo=f"IMG_{h[:8]}", cached=True, cost_usd=0.0))
        exs.append((h, ex))

    sign_unmatched = False
    if room_id is None:
        for _, ex in exs:
            if ex.doc_type == "room_tag":
                # signs may show the code ("GF-WH-A") or only the name ("WHITE SPACE A")
                seen = norm(ex.room_id.value)
                hit = next((r for r, row in rec.rooms.items() if seen and seen in (norm(r), norm(row["name"]))), None)
                room_id = room_id or hit
                sign_unmatched = sign_unmatched or hit is None
        sign_unmatched = sign_unmatched and room_id is None

    verdicts: list[ItemVerdict] = []
    for h, ex in exs:
        if h is None:
            verdicts.append(cannot_match("IMG_refused", None, "model declined to read this photo"))
            continue
        ref = f"IMG_{h[:8]}"
        if ex.doc_type == "room_tag":
            ledger.record(h, room_id, ex, {})
        elif ex.doc_type == "unknown" or ex.legibility < MIN_LEGIBILITY:
            ledger.record(h, room_id, ex, {})
            verdicts.append(cannot_match(ref, None, "photo not readable or not equipment"))
        elif ex.doc_type == "packing_slip":
            ledger.record(h, room_id, ex, slip_receipts(ex, rec))
            verdicts += judge_slip(ex, rec, ledger.totals(), ref)
        else:
            ledger.record(h, room_id, ex, {})
            v = judge_nameplate(ex, rec, room_id, ref)
            if sign_unmatched and v.status == "MATCH":  # a location check was intended but could not run
                v = cannot_match(ref, ex.model, "room sign not matched to a known room; location not checked",
                                 v.po_ref, v.confidence)
            verdicts.append(v)

    return CheckResult(check_id=uuid.uuid4().hex[:12], room_id=room_id, verdicts=verdicts,
                       actions=draft_actions(verdicts, rec), model=model, cost_usd=round(cost, 5),
                       latency_ms=int((time.perf_counter() - t0) * 1000), calls=calls)


if __name__ == "__main__":  # smoke test: python -m plumbline.core <project_dir> <image> [room_id]
    from plumbline.extract import make_extractor

    project, image = Path(sys.argv[1]), Path(sys.argv[2])
    mt = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
    r = check_photos([(image.read_bytes(), mt)], sys.argv[3] if len(sys.argv) > 3 else None,
                     project, Ledger(Path("smoke.db")), make_extractor())
    print(json.dumps(r.model_dump(), indent=2))
