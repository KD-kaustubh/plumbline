"""Photo → Extraction. Claude only transcribes; it never sees project records, so it cannot invent matches."""

import base64
import functools
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Protocol

from pydantic import ValidationError

from plumbline.schema import Extraction

# USD per million tokens (input, output), checked 2026-11-27
PRICES = {"claude-opus-5-5": (4.00, 20.00), "claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50),
          "anthropic/claude-haiku-5.5": (0.10, 0.50), "gpt-4.1-mini": (0.40, 1.60)}
# shortcut: Groq models are not priced here (free tier; Groq returns no cost), so their cost reports as $0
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
- model: the manufacturer's model, type or part number only (labelled Model, Type, Typ, Tipo, Cat. No., Part No., P/N
  or (P)), without the label word. Never a description such as "CHARGER, 350 kVA". If no such code is printed, null.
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
    provider: str

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]: ...


class ClaudeExtractor:
    provider = "anthropic"

    def __init__(self, model: str = "claude-opus-5-5", client=None):
        import anthropic

        if client is None and not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
            # same signal as a missing AIPIPE_TOKEN / GROQ_API_KEY; the SDK would only fail later with a TypeError
            raise KeyError("ANTHROPIC_API_KEY")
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
                 "model": resp.model, "requested_model": self.model, "provider": self.provider}
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            return Extraction.empty(), {**usage, "refused": True}
        return resp.parsed_output, usage


def _post_json(url: str, headers: dict, body: dict, tries: int = 4) -> dict:
    """POST JSON; on 429 (rate limit) wait what the provider asks (max 60 s) and retry, then give up."""
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == tries - 1:
                raise
            wait = e.headers.get("retry-after") if e.headers else None
            time.sleep(min(60.0, float(wait)) if wait and wait.replace(".", "", 1).isdigit() else 15.0 * (attempt + 1))


class AIPipeExtractor:
    """Same job through AI Pipe (OpenAI-style chat API), for users without an Anthropic key."""

    provider = "aipipe"
    url: str | None = None  # None: route by model id (AI Pipe's OpenRouter or OpenAI proxy)
    response_format: dict | None = None  # None: the Extraction JSON schema
    max_tokens = 4000

    def __init__(self, model: str = "gpt-4.1-mini", token: str | None = None, post=_post_json, account: str | None = None):
        self.model, self.post, self.account = model, post, account  # account: "primary" | "secondary" with two AI Pipe keys
        self.token = token or os.environ.get("AIPIPE_API_KEY") or os.environ["AIPIPE_TOKEN"]

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        data_url = f"data:{media_type};base64,{base64.standard_b64encode(image).decode()}"
        via_openrouter = self.url is None and "/" in self.model
        body = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "response_format": self.response_format or {"type": "json_schema",
                                "json_schema": {"name": "extraction", "schema": Extraction.model_json_schema()}},
            "messages": [
                {"role": "system", "content": PROMPT + "\nReply with one JSON object that matches the schema, nothing else."},
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": data_url}},
                                             {"type": "text", "text": "Transcribe this photo."}]},
            ],
        }
        if via_openrouter:
            body["usage"] = {"include": True}  # OpenRouter returns the real cost
        resp = self.post(self.url or (AIPIPE_OPENROUTER if via_openrouter else AIPIPE_OPENAI), {"Authorization": f"Bearer {self.token}", "User-Agent": "plumbline/0.1"}, body)
        u = resp.get("usage") or {}
        # None when the provider sent no usage: unknown, not zero
        usage = {"input_tokens": u.get("prompt_tokens"), "output_tokens": u.get("completion_tokens"),
                 "model": self.model, "served_model": resp.get("model"), "requested_model": self.model,
                 "provider": self.provider, "account": self.account}
        if "cost" in u:
            usage["cost_usd"] = u["cost"]
        choice = (resp.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        try:
            return Extraction.model_validate(_fill_absent(json.loads(text))), usage
        except (ValueError, ValidationError):
            return Extraction.empty(), {**usage, "refused": True}


class GroqExtractor(AIPipeExtractor):
    """Groq's OpenAI-compatible API with a vision model; used as the fallback when AI Pipe fails."""

    provider = "groq"
    DEFAULT_MODEL = "qwen/qwen3.8-27b"  # the vision model this account's Groq key lists (checked 2026-11-28)
    url = "https://api.groq.com/openai/v1/chat/completions"
    max_tokens = 1500  # Groq counts max_tokens against the per-minute token limit (8000 on the free tier); a reply is ~500-900

    def __init__(self, model: str | None = None, token: str | None = None, post=_post_json):
        super().__init__(model or self.DEFAULT_MODEL, token or os.environ["GROQ_API_KEY"], post)


def _provider_errors() -> tuple:
    """Provider failures: urllib's HTTPError/URLError/timeouts are OSErrors; the Anthropic SDK has its own.
    The SDK is only in sys.modules once a ClaudeExtractor was built, so it is never imported just to catch errors:
    importing it can take ~20 s, which made MCP clients time out on connect."""
    sdk = sys.modules.get("anthropic")
    return (OSError, sdk.APIError) if sdk else (OSError,)


MALFORMED = {400, 413, 415, 422}  # the request itself is bad: another account of the same provider would refuse it too


def _reason(e: Exception) -> str:
    """Short, key-free reason for the call metadata: never the provider's response body."""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError):
        return "timeout"
    return "network error" if isinstance(e, OSError) else type(e).__name__


class FallbackExtractor:
    """Try each provider in turn: a network/HTTP error or an unusable reply moves on to the next one."""

    def __init__(self, *extractors):
        self.extractors = extractors
        self.model = extractors[0].model
        self.provider = extractors[0].provider

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        tried, reasons, spent, complete, last_error, skip = [], [], 0.0, True, None, set()
        for ex in self.extractors:
            if ex.provider in skip:
                continue
            name = f"{ex.model} via {ex.provider} {ex.account}" if getattr(ex, "account", None) else ex.model
            try:
                result, usage = ex(image, media_type)
            except _provider_errors() as e:
                tried.append(name)
                reasons.append(_reason(e))
                if getattr(e, "code", None) in MALFORMED:
                    skip.add(ex.provider)
                last_error = e
                continue
            spent += cost_usd(usage)
            complete = complete and known_cost(usage) is not None
            if usage.get("refused") and ex is not self.extractors[-1]:
                tried.append(name)
                reasons.append("unusable reply")
                continue
            return result, {**usage, "cost_usd": spent, "cost_complete": complete,
                            **({"fallback_from": tried, "fallback_reasons": reasons} if tried else {})}
        raise last_error


def _fill_absent(d: dict) -> dict:
    """Non-strict JSON mode lets the model skip fields that do not apply; absent means not visible (null / empty)."""
    blank = Extraction.empty().model_dump()
    return {**blank, **{k: v for k, v in d.items() if v is not None}} if isinstance(d, dict) else d


def make_extractor():
    """PLUMBLINE_PROVIDER = anthropic (default, ANTHROPIC_API_KEY) | aipipe (AIPIPE_API_KEY or AIPIPE_TOKEN) | groq (GROQ_API_KEY).
    PLUMBLINE_MODEL overrides the model. AIPIPE_API_KEY_SECONDARY (another AI Pipe account) is tried next,
    and with GROQ_API_KEY set, Groq is the last fallback."""
    model = os.environ.get("PLUMBLINE_MODEL")
    provider = os.environ.get("PLUMBLINE_PROVIDER", "anthropic")
    if provider == "groq":
        return GroqExtractor(model)
    kw = {"model": model} if model else {}
    chain = [AIPipeExtractor(**kw) if provider == "aipipe" else ClaudeExtractor(**kw)]
    second = os.environ.get("AIPIPE_API_KEY_SECONDARY")
    if provider == "aipipe" and second and second != chain[0].token:
        chain[0].account = "primary"
        chain.append(AIPipeExtractor(**kw, token=second, account="secondary"))
    if os.environ.get("GROQ_API_KEY"):  # Groq takes over whenever every earlier provider fails
        chain.append(GroqExtractor(os.environ.get("PLUMBLINE_GROQ_MODEL")))
    for ex in chain[:-1]:  # a rate-limited AI Pipe account retries once, then hands off instead of waiting minutes
        if isinstance(ex, AIPipeExtractor):
            ex.post = functools.partial(_post_json, tries=2)
    return FallbackExtractor(*chain) if len(chain) > 1 else chain[0]


class FakeExtractor:
    """Test double: returns a prepared Extraction per image hash, counts calls."""

    model = "fake"
    provider = "fake"

    def __init__(self, mapping: dict[str, Extraction]):
        self.mapping, self.calls = mapping, 0

    def __call__(self, image: bytes, media_type: str) -> tuple[Extraction, dict]:
        self.calls += 1
        return self.mapping.get(sha256(image), Extraction.empty()), {"input_tokens": 0, "output_tokens": 0, "model": "fake"}


def cost_usd(usage: dict) -> float:
    """Best-known cost for summing; an unknown cost counts as 0 here (see known_cost for the honest value)."""
    if "cost_usd" in usage:  # provider-reported cost wins over our price table
        return usage["cost_usd"]
    # a fallback model may answer; price unknown models at the requested model's rate
    pin, pout = PRICES.get(usage["model"]) or PRICES.get(usage.get("requested_model", ""), (0.0, 0.0))
    return (usage["input_tokens"] or 0) * pin / 1e6 + (usage["output_tokens"] or 0) * pout / 1e6


def known_cost(usage: dict) -> float | None:
    """Cost only when the provider reported it or we can price reported tokens; None otherwise (e.g. Groq free tier)."""
    if usage.get("cost_complete") is False:
        return None
    if "cost_usd" in usage:
        return usage["cost_usd"]
    if usage.get("input_tokens") is None or usage.get("output_tokens") is None:
        return None
    if usage["model"] not in PRICES and usage.get("requested_model", "") not in PRICES:
        return None
    return cost_usd(usage)
