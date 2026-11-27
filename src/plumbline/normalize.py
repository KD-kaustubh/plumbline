"""Model-number / tag normalisation and fuzzy scoring for linking OCR text to records."""

import re

from rapidfuzz import fuzz

FUZZY_MIN = 0.90
_OCR_DIGIT = {"O": "0", "I": "1", "L": "1", "S": "5", "B": "8"}


def norm(s: str | None) -> str:
    """Uppercase, drop non-alphanumerics, fix letter-for-digit OCR slips next to digits."""
    t = re.sub(r"[^A-Z0-9]", "", (s or "").upper())
    out = []
    for i, ch in enumerate(t):
        near_digit = (i > 0 and t[i - 1].isdigit()) or (i + 1 < len(t) and t[i + 1].isdigit())
        out.append(_OCR_DIGIT.get(ch, ch) if near_digit and ch in _OCR_DIGIT else ch)
    return "".join(out)


def score(a: str | None, b: str | None) -> float:
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    # digits carry ratings and sizes: any digit mismatch means a different product
    if re.sub(r"\D", "", na) != re.sub(r"\D", "", nb):
        return min(0.5, fuzz.ratio(na, nb) / 100)
    return fuzz.ratio(na, nb) / 100
