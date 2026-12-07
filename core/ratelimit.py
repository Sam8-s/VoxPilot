"""Tiny helpers to recognise a rate-limit error from any provider (pure Python, testable)."""
import re


def looks_rate_limited(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    text = str(exc).lower()
    return code == 429 or "resource_exhausted" in text or "429" in text or "rate limit" in text or "quota" in text


def retry_seconds(exc: Exception, default: int = 60) -> int:
    m = re.search(r"retry[^0-9]{0,20}(\d+(?:\.\d+)?)\s*s", str(exc), re.I)
    return int(float(m.group(1))) + 1 if m else default
