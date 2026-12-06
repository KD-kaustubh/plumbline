"""Shared JSON contract for every Plumbline tool. Other agents (Amber) consume these shapes."""

from typing import Literal

from pydantic import BaseModel, Field as PField, computed_field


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

    @computed_field
    @property
    def role(self) -> Literal["observed", "expected", "derived"]:
        """observed: read from the photo by the model. expected: a project record row. derived: counted by Plumbline."""
        return "observed" if self.source == "photo" else "derived" if self.source == "ledger" else "expected"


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
    confidence: float  # extraction_confidence x match_score; the model's own reading confidence is not calibrated
    needs_human: bool
    extraction_confidence: float | None = None  # lowest model-reported confidence among the fields used
    match_score: float | None = None  # how closely the read model/tag matched the record (1.0 = exact)


class ActionDraft(BaseModel):
    kind: Literal["HOLD_TAG", "SHORTAGE_CLAIM", "BACKORDER_REQUEST", "RFI"]
    title: str
    body: str
    refs: list[str]
    requires_approval: Literal[True] = True


class ModelCall(BaseModel):
    """One photo's trip to the vision model (or to the ledger cache). None means the provider did not report it."""

    photo: str  # IMG_<first 8 hex of sha256>
    cached: bool  # True: transcription reused from the ledger, no model call
    provider: str | None = None  # anthropic | aipipe | groq | fake
    account: str | None = None  # primary | secondary when two AI Pipe keys are configured
    requested_model: str | None = None
    model: str | None = None  # model that answered
    fallback_from: list[str] = []  # models that failed before this one answered
    fallback_reasons: list[str] = []  # why each one failed, e.g. "HTTP 429", "timeout", "unusable reply"
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None  # provider-reported or priced from our table; None when neither is known
    duration_ms: int | None = None
    refused: bool = False


class CheckResult(BaseModel):
    check_id: str
    room_id: str | None
    verdicts: list[ItemVerdict]
    actions: list[ActionDraft]
    model: str
    cost_usd: float
    latency_ms: int
    calls: list[ModelCall] = []  # added later; older stored checks have none


class StoredCheck(CheckResult):
    """A CheckResult as kept in the ledger: when it ran and its worst verdict (None when it judged no item)."""

    at: str
    worst: Code | None
