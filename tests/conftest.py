from pathlib import Path

import pytest

from plumbline.records import load_records
from plumbline.schema import Extraction, Field, Rating, SlipLine

ALPHA = Path(__file__).parents[1] / "data" / "project_alpha"
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def png(tag: bytes) -> bytes:
    """Bytes that pass the image check at the web/MCP boundary (PNG signature + a unique tail for the hash)."""
    return PNG_SIG + tag


def f(value, conf=0.95):
    return Field(value=value, confidence=conf if value is not None else 0, bbox=[0.1, 0.1, 0.5, 0.2] if value else None)


def plate(model, tag=None, conf=0.95, ratings=None, mfr="Arcton Thermal"):
    ex = Extraction.empty()
    return ex.model_copy(update={
        "doc_type": "nameplate", "manufacturer": f(mfr), "model": f(model, conf), "tag": f(tag),
        "serial": f("SN-0001"), "legibility": 0.9,
        "ratings": [Rating(name=n, value=f(v), unit=u) for n, v, u in (ratings or [])],
    })


def slip(po, lines):
    """lines: list of (model, qty, po_line, tag)"""
    ex = Extraction.empty()
    return ex.model_copy(update={
        "doc_type": "packing_slip", "po_ref": f(po), "legibility": 0.9,
        "lines": [SlipLine(description=f("item"), model=f(m), qty=f(str(q)), po_line=f(ln), tag=f(t))
                  for m, q, ln, t in lines],
    })


def room_tag(room_id):
    ex = Extraction.empty()
    return ex.model_copy(update={"doc_type": "room_tag", "room_id": f(room_id), "legibility": 0.9})


@pytest.fixture
def alpha():
    return load_records(ALPHA)
