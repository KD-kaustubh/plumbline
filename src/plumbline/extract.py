"""Photo → Extraction. Claude only transcribes; it never sees project records, so it cannot invent matches."""

import base64
import hashlib
from typing import Protocol

from plumbline.schema import Extraction

# USD per million tokens (input, output), checked 2026-11-27
PRICES = {"claude-opus-5-5": (4.00, 20.00), "claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50)}

PROMPT = """You transcribe one photo from a construction or data-centre job site into structured fields.

Rules:
- Transcribe only what is printed or written in the photo. Never infer, complete or correct a value.
  If a field is not visible or not legible, set value to null and confidence to 0.
- confidence (0-1) is how sure you are that the transcription is exactly right, character for character.
- bbox is the field's box in normalised image coordinates [x0, y0, x1, y1], 0-1, origin top-left; null if no value.
- doc_type: "nameplate" (equipment rating plate), "packing_slip" (delivery note / packing list),
  "delivery_tag" (shipping or equipment tag label), "room_tag" (room or door sign), or "unknown" (anything else,
  including photos that are too blurred to read).
- tag: a project equipment tag such as "CH-2" or "PDU-A3" only if a tag label or sticker shows one.
- room_id: only for room signs, exactly as printed (e.g. "L3-PR-02").
- ratings: one entry per printed rating. Use these lowercase names where they fit: voltage, capacity, sccr,
  refrigerant, phase, frequency, current, weight. "capacity" is the unit's main size rating (TR, kW, kVA, A, hp).
  Put the number in value and the unit exactly as printed in unit.
- packing slips: po_ref is the purchase order number; one lines entry per item row with description, model,
  qty (number only), po_line (the PO line or item number printed for that row) and tag if printed.
- Fields that do not apply to this doc_type: value null, confidence 0.
- legibility (0-1): how readable the photo is overall."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Extractor(Protocol):
    model: str

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]: ...


class ClaudeExtractor:
    def __init__(self, model: str = "claude-opus-5-5", client=None):
        import anthropic

        self.model = model
        self.client = client or anthropic.Anthropic()

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        resp = self.client.beta.messages.parse(
            model=self.model,
            max_tokens=16000,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=PROMPT,
            output_format=Extraction,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                             "data": base64.standard_b64encode(image).decode()}},
                {"type": "text", "text": "Transcribe this photo."},
            ]}],
        )
        usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
                 "model": resp.model, "requested_model": self.model}
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            return Extraction.empty(), {**usage, "refused": True}
        return resp.parsed_output, usage


class FakeExtractor:
    """Test double: returns a prepared Extraction per image hash, counts calls."""

    model = "fake"

    def __init__(self, mapping: dict[str, Extraction]):
        self.mapping, self.calls = mapping, 0

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        self.calls += 1
        return self.mapping.get(sha256(image), Extraction.empty()), {"input_tokens": 0, "output_tokens": 0, "model": "fake"}


def cost_usd(usage: dict) -> float:
    # a fallback model may answer; price unknown models at the requested model's rate
    pin, pout = PRICES.get(usage["model"]) or PRICES.get(usage.get("requested_model", ""), (0.0, 0.0))
    return usage["input_tokens"] * pin / 1e6 + usage["output_tokens"] * pout / 1e6
