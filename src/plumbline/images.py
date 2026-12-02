"""Validate photos at the trust boundary (web API and MCP): real image bytes, supported type, size cap."""

import base64
import binascii

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_BYTES = 10 * 1024 * 1024
MAX_IMAGES = 6


class ImageError(ValueError):
    """A photo was rejected; the message is safe to show to the caller."""


def sniff(data: bytes) -> str | None:
    """The image type the bytes actually are (from their signature), or None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_bytes(data: bytes, declared: str | None = None) -> tuple[bytes, str]:
    """Return (data, media_type) where media_type comes from the bytes, not from the caller's label."""
    if declared is not None and declared not in IMAGE_TYPES:
        raise ImageError("Photos must be JPEG, PNG, WebP or GIF.")
    if not data:
        raise ImageError("A photo was empty.")
    if len(data) > MAX_BYTES:
        raise ImageError("Each photo must be under 10 MB.")
    actual = sniff(data)
    if actual is None:
        raise ImageError("A photo is not a JPEG, PNG, WebP or GIF image.")
    return data, actual


def decode_b64(data_b64: object, declared: str | None = None) -> tuple[bytes, str]:
    """Decode one base64 photo and validate it. Rejects malformed base64 before allocating a huge buffer."""
    if not isinstance(data_b64, str) or not data_b64:
        raise ImageError("A photo is missing its base64 data.")
    if len(data_b64) > (MAX_BYTES * 4) // 3 + 8:
        raise ImageError("Each photo must be under 10 MB.")
    try:
        data = base64.b64decode(data_b64, validate=True)
    except (binascii.Error, ValueError):
        raise ImageError("A photo could not be decoded (invalid base64).") from None
    return check_bytes(data, declared)
