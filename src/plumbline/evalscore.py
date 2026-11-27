"""Scoring for the held-out eval: compares the multiset of verdict statuses per case."""

from collections import Counter


def score_cases(rows: list[tuple[list[str], list[str]]]) -> dict:
    """rows: (expected statuses, predicted statuses) per case."""
    codes = sorted({c for e, p in rows for c in e + p})
    per = {c: {"tp": 0, "fp": 0, "fn": 0} for c in codes}
    false_match = exact = n_pred = n_cannot = 0
    for exp, pred in rows:
        e, p = Counter(exp), Counter(pred)
        for c in codes:
            tp = min(e[c], p[c])
            per[c]["tp"] += tp
            per[c]["fp"] += p[c] - tp
            per[c]["fn"] += e[c] - tp
        false_match += max(0, p["MATCH"] - e["MATCH"])  # a real problem reported as fine
        exact += e == p
        n_pred += len(pred)
        n_cannot += p["CANNOT_MATCH"]
    for v in per.values():
        v["precision"] = v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else 0.0
        v["recall"] = v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else 0.0
    return {"per_code": per, "false_match": false_match, "exact_cases": exact, "cases": len(rows),
            "cannot_match_rate": n_cannot / n_pred if n_pred else 0.0}
