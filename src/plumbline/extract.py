"""Photo → Extraction. Claude only transcribes; it never sees project records, so it cannot invent matches."""

import base64
import hashlib
import json
import os
import urllib.request
from typing import Protocol

from pydantic import ValidationError

from plumbline.schema import Extraction

# USD per million tokens (input, output), checked 2026-11-27
PRICES = {"claude-opus-5-5": (4.00, 20.00), "claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50),
          "anthropic/claude-haiku-5.5": (0.10, 0.50), "gpt-4.1-mini": (0.40, 1.60)}
AIPIPE_OPENROUTER = "https://aipipe.org/openrouter/v1/chat/completions"  # model ids with a "/" (anthropic/..., google/...)
AIPIPE_OPENAI = "https://aipipe.org/openai/v1/chat/completions"  # plain OpenAI model ids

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


def _post_json(url: str, headers: dict, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


class AIPipeExtractor:
    """Same job through AI Pipe (OpenAI-style chat API), for users without an Anthropic key."""

    def __init__(self, model: str = "gpt-4.1-mini", token: str | None = None, post=_post_json):
        self.model, self.post = model, post
        self.token = token or os.environ["AIPIPE_TOKEN"]

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        data_url = f"data:{media_type};base64,{base64.standard_b64encode(image).decode()}"
        via_openrouter = "/" in self.model
        body = {
            "model": self.model,
            "max_tokens": 4000,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "extraction", "schema": Extraction.model_json_schema()}},
            "messages": [
                {"role": "system", "content": PROMPT + "\nReply with one JSON object that matches the schema, nothing else."},
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": data_url}},
                                             {"type": "text", "text": "Transcribe this photo."}]},
            ],
        }
        if via_openrouter:
            body["usage"] = {"include": True}  # OpenRouter returns the real cost
        resp = self.post(AIPIPE_OPENROUTER if via_openrouter else AIPIPE_OPENAI, {"Authorization": f"Bearer {self.token}", "User-Agent": "plumbline/0.1"}, body)
        u = resp.get("usage") or {}
        usage = {"input_tokens": u.get("prompt_tokens", 0), "output_tokens": u.get("completion_tokens", 0),
                 "model": self.model, "served_model": resp.get("model"), "requested_model": self.model}
        if "cost" in u:
            usage["cost_usd"] = u["cost"]
        choice = (resp.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        try:
            return Extraction.model_validate(_fill_absent(json.loads(text))), usage
        except (ValueError, ValidationError):
            return Extraction.empty(), {**usage, "refused": True}


def _fill_absent(d: dict) -> dict:
    """Non-strict JSON mode lets the model skip fields that do not apply; absent means not visible (null / empty)."""
    blank = Extraction.empty().model_dump()
    return {**blank, **{k: v for k, v in d.items() if v is not None}} if isinstance(d, dict) else d


def make_extractor():
    """PLUMBLINE_PROVIDER=aipipe (needs AIPIPE_TOKEN) or anthropic (default, needs ANTHROPIC_API_KEY); PLUMBLINE_MODEL overrides."""
    model = os.environ.get("PLUMBLINE_MODEL")
    if os.environ.get("PLUMBLINE_PROVIDER", "anthropic") == "aipipe":
        return AIPipeExtractor(**({"model": model} if model else {}))
    return ClaudeExtractor(**({"model": model} if model else {}))


class FakeExtractor:
    """Test double: returns a prepared Extraction per image hash, counts calls."""

    model = "fake"

    def __init__(self, mapping: dict[str, Extraction]):
        self.mapping, self.calls = mapping, 0

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        self.calls += 1
        return self.mapping.get(sha256(image), Extraction.empty()), {"input_tokens": 0, "output_tokens": 0, "model": "fake"}


def cost_usd(usage: dict) -> float:
    if "cost_usd" in usage:  # provider-reported cost wins over our price table
        return usage["cost_usd"]
    # a fallback model may answer; price unknown models at the requested model's rate
    pin, pout = PRICES.get(usage["model"]) or PRICES.get(usage.get("requested_model", ""), (0.0, 0.0))
    return usage["input_tokens"] * pin / 1e6 + usage["output_tokens"] * pout / 1e6
