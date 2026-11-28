"""Run Plumbline on the held-out cases and report accuracy, false-MATCH count, latency and cost. Spends API credit.

Run: uv run python eval/run.py [--model claude-opus-5-5] [--limit N]
"""

import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path

from plumbline.core import check_photos
from plumbline.evalscore import score_cases
import os

from plumbline.extract import make_extractor
from plumbline.ledger import Ledger

ROOT = Path(__file__).parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=str(ROOT.parent / "data" / "project_beta"))
    ap.add_argument("--cases", default=str(ROOT / "cases_beta.jsonl"))
    ap.add_argument("--model", default=None, help="overrides PLUMBLINE_MODEL")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    cases = [json.loads(line) for line in Path(a.cases).read_text(encoding="utf-8").splitlines() if line.strip()]
    cases = cases[: a.limit] if a.limit else cases
    if a.model:
        os.environ["PLUMBLINE_MODEL"] = a.model
    ex = make_extractor()
    a.model = ex.model
    rows, details, lat, cost = [], [], [], 0.0
    for c in cases:
        images = [((ROOT / p).read_bytes(), "image/png" if p.endswith(".png") else "image/jpeg") for p in c["images"]]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            lg = Ledger(Path(td) / "l.db")  # fresh ledger: cases are independent
            t0 = time.perf_counter()
            try:
                r = check_photos(images, c["room_id"], Path(a.project), lg, ex)
            except Exception as e:  # one network failure must not end the run; it is reported as ERROR
                r = None
                print(f"{c['id']}: ERROR {type(e).__name__}: {e}")
            finally:
                lg.db.close()
            lat.append(time.perf_counter() - t0)
        cost += r.cost_usd if r else 0.0
        pred = [v.status for v in r.verdicts] if r else ["ERROR"]
        rows.append((c["expected"], pred))
        details.append({"id": c["id"], "expected": c["expected"], "predicted": pred,
                        "confidence": [v.confidence for v in r.verdicts] if r else [], "cost_usd": r.cost_usd if r else 0.0,
                        "messages": [f.message for v in r.verdicts for f in v.findings] if r else []})
        print(f"{c['id']:<32} exp={c['expected']} got={pred}", flush=True)

    s = score_cases(rows)
    s.update(model=a.model, mean_latency_s=round(statistics.mean(lat), 2),
             p90_latency_s=round(sorted(lat)[int(0.9 * (len(lat) - 1))], 2),
             mean_cost_usd=round(cost / len(cases), 4), total_cost_usd=round(cost, 4), details=details)
    stem = Path(a.cases).stem.replace("cases_", "")
    out = ROOT / f"results_{stem}_{a.model.replace('/', '_')}.json"
    out.write_text(json.dumps(s, indent=2), encoding="utf-8")
    print(f"\nexact {s['exact_cases']}/{s['cases']}  false-MATCH {s['false_match']}  "
          f"CANNOT_MATCH rate {s['cannot_match_rate']:.0%}  latency mean {s['mean_latency_s']}s p90 {s['p90_latency_s']}s  "
          f"cost/case ${s['mean_cost_usd']}")
    for code, v in s["per_code"].items():
        print(f"  {code:<15} precision {v['precision']:.2f}  recall {v['recall']:.2f}  (tp {v['tp']} fp {v['fp']} fn {v['fn']})")
    print(f"written {out}")


if __name__ == "__main__":
    main()
