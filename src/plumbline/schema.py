"""Shared JSON contract for every Plumbline tool. Other agents (Amber) consume these shapes."""

from typing import Literal

from pydantic import BaseModel, Field as PField


class Field(BaseModel):
    """One transcribed value. `value` is only what is printed; null when not legible."""

    value: str | None
    confidence: float = PField(ge=0, le=1)
    bbox: list[float] | None = None  # normalised [x0, y0, x1, y1]


class Rating(BaseModel):
    name: str
    value: Field
    unit: str | None


class SlipLine(BaseModel):
    description: Field
    model: Field
    qty: Field
    po_line: Field  # line/item number printed on the slip, if any
    tag: Field


DocType = Literal["nameplate", "packing_slip", "delivery_tag", "room_tag", "unknown"]


class Extraction(BaseModel):
    doc_type: DocType
    manufacturer: Field
    model: Field
    serial: Field
    tag: Field
    po_ref: Field
    room_id: Field
    ratings: list[Rating]
    lines: list[SlipLine]
    legibility: float = PField(ge=0, le=1)

    @classmethod
    def empty(cls) -> "Extraction":
        blank = Field(value=None, confidence=0)
        return cls(doc_type="unknown", manufacturer=blank, model=blank, serial=blank, tag=blank,
                   po_ref=blank, room_id=blank, ratings=[], lines=[], legibility=0)


class Evidence(BaseModel):
    source: Literal["photo", "po", "submittal", "spec", "drawing", "ledger"]
    ref: str
    detail: str


Code = Literal["MATCH", "SHORT", "OVER", "WRONG_LOCATION", "NOT_APPROVED", "SPEC_DEVIATION", "CANNOT_MATCH"]

SEVERITY: dict[str, int] = {
    "CANNOT_MATCH": 6, "WRONG_LOCATION": 5, "NOT_APPROVED": 4,
    "SPEC_DEVIATION": 3, "SHORT": 2, "OVER": 1, "MATCH": 0,
}


def worst(codes: list[str]) -> str:
    return max(codes, key=SEVERITY.__getitem__)


class Finding(BaseModel):
    code: Code
    message: str
    evidence: list[Evidence] = PField(min_length=1)


class ItemVerdict(BaseModel):
    tag: str | None
    po_ref: str | None
    status: Code
    findings: list[Finding]
    confidence: float
    needs_human: bool


class ActionDraft(BaseModel):
    kind: Literal["HOLD_TAG", "SHORTAGE_CLAIM", "BACKORDER_REQUEST", "RFI"]
    title: str
    body: str
    refs: list[str]
    requires_approval: Literal[True] = True


class CheckResult(BaseModel):
    check_id: str
    room_id: str | None
    verdicts: list[ItemVerdict]
    actions: list[ActionDraft]
    model: str
    cost_usd: float
    latency_ms: int
