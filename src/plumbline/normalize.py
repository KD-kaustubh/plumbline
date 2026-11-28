"""Model-number / tag normalisation and fuzzy scoring for linking OCR text to records."""

import re

from rapidfuzz import fuzz

FUZZY_MIN = 0.90
_OCR_DIGIT = {"O": "0", "I": "1", "L": "1", "S": "5", "B": "8"}


def norm(s: str | None) -> str:
    """Uppercase, drop non-alphanumerics, fix letter-for-digit OCR slips next to digits."""
    t = "".join(c for c in (s or "").upper() if c.isalnum())  # keeps non-Latin letters (Cyrillic, Greek)
    while True:  # repeat so runs like "4OOO" convert fully
        out = []
        for i, ch in enumerate(t):
            near_digit = (i > 0 and t[i - 1].isdigit()) or (i + 1 < len(t) and t[i + 1].isdigit())
            out.append(_OCR_DIGIT[ch] if near_digit and ch in _OCR_DIGIT else ch)
        new = "".join(out)
        if new == t:
            return t
        t = new


def score(a: str | None, b: str | None) -> float:
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    # digits carry ratings and sizes: any digit mismatch means a different product
    same_digits = re.sub(r"\D", "", na) == re.sub(r"\D", "", nb)
    short, long_ = sorted((na, nb), key=len)
    # a label word around the code ("FRAME MS 711-2", "(P) 1450758-01-E") still links when the digits agree
    if same_digits and len(short) >= 4 and any(c.isdigit() for c in short) and any(c.isalpha() for c in short) and short in long_:
        return 0.95
    if not same_digits:
        return min(0.5, fuzz.ratio(na, nb) / 100)
    return fuzz.ratio(na, nb) / 100
