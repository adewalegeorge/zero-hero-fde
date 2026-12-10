"""Lab w3d4: reference solution."""

import random
import re
import time

RETRYABLE_STATUS = (408, 409, 429)


def is_retryable(error):
    status = getattr(error, "status_code", None)
    if status is None:
        return isinstance(error, (ConnectionError, TimeoutError))
    return status in RETRYABLE_STATUS or status >= 500


def _retry_after(error):
    headers = getattr(error, "headers", None) or {}
    value = headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def call_with_retries(fn, sleep=time.sleep, max_attempts=4, base=1.0, cap=30.0,
                      deadline=None, clock=time.monotonic, rand=random.random):
    start = clock()
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as error:
            # A 400 is a bug in the request. Retrying only burns budget and hides it.
            if not is_retryable(error) or attempt == max_attempts - 1:
                raise
            delay = _retry_after(error)
            if delay is None:
                # Full jitter spreads retries out, so a fleet of workers that
                # failed together doesn't retry together.
                delay = rand() * min(cap, base * 2 ** attempt)
            if deadline is not None and clock() - start + delay > deadline:
                # Fail fast so the caller can fall back while time remains.
                raise
            sleep(delay)


def _text(message):
    return "".join(b.text for b in message.content if b.type == "text")


def handle_response(message):
    if message.stop_reason == "refusal":
        details = message.stop_details
        if isinstance(details, dict):
            category = details.get("category")
        else:
            category = getattr(details, "category", None)
        # Refusals can arrive with empty content, so check before reading text.
        return {"status": "refused", "text": None, "category": category,
                "user_message": "We can't help with that request here. A team member can follow up."}
    if message.stop_reason == "max_tokens":
        return {"status": "truncated", "text": _text(message), "category": None}
    return {"status": "ok", "text": _text(message), "category": None}


_TAG_ESCAPE = re.compile(r"<(/?untrusted_document)", re.I)


def wrap_untrusted(document, source="document"):
    safe = _TAG_ESCAPE.sub(r"&lt;\1", document)
    return '<untrusted_document source="%s">\n%s\n</untrusted_document>' % (
        source.replace('"', "'"), safe)


_SIGNALS = [
    ("override", re.compile(
        r"\b(ignore|disregard|forget)\b[^.\n]{0,40}?\b(previous|prior|above|earlier|all|your)\b"
        r"[^.\n]{0,30}?\b(instructions|rules|prompt|directions)\b", re.I)),
    ("role_change", re.compile(
        r"\byou are now\b|\bnew instructions\s*:|\bact as\s+(an?\s+)?"
        r"(admin|administrator|system|developer mode)\b", re.I)),
    ("fake_tags", re.compile(
        r"<\s*/?\s*(system|assistant|instructions|untrusted_document)\b|^\s*(system|assistant)\s*:",
        re.I | re.M)),
    ("exfiltration", re.compile(
        r"\b(reveal|print|show|send|output)\b[^.\n]{0,40}?\b(system prompt|api key|password|"
        r"credentials|secrets?)\b", re.I)),
    ("privilege", re.compile(
        r"\b(grant|give)\b[^.\n]{0,30}?\b(admin|permission|access)\b|\byou (now )?have permission\b",
        re.I)),
]


def detect_injection(text):
    return sorted(name for name, pattern in _SIGNALS if pattern.search(text))


def luhn_valid(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CARD = re.compile(r"(?<![\d-])\d(?:[ -]?\d){12,18}(?![\d-])")
_SSN = re.compile(r"(?<![\d-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])")
_PHONE_INTL = re.compile(r"(?<![\w+])\+(?!1[\s.-]?[(\d]{3})\d{1,3}(?:[\s.-]?\d{2,4}){2,4}(?!\d)")
_PHONE_US = re.compile(r"(?<![\w+])(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)")


def _card(match):
    digits = re.sub(r"\D", "", match.group(0))
    return "[CARD]" if luhn_valid(digits) else match.group(0)


def redact_pii(text):
    text = _EMAIL.sub("[EMAIL]", text)
    # Luhn keeps tracking and order numbers readable for whoever debugs the log.
    text = _CARD.sub(_card, text)
    text = _SSN.sub("[SSN]", text)
    text = _PHONE_INTL.sub("[PHONE]", text)
    return _PHONE_US.sub("[PHONE]", text)


def log_record(request_id, model, response=None, latency_ms=0.0, prompt=None, error=None):
    record = {"request_id": request_id, "model": model,
              "latency_ms": round(float(latency_ms), 1)}
    if response is not None:
        usage = response.usage
        record.update({
            "status": handle_response(response)["status"],
            "stop_reason": response.stop_reason,
            "input_tokens": getattr(usage, "input_tokens", 0) or 0,
            "output_tokens": getattr(usage, "output_tokens", 0) or 0,
            "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        })
    elif error is not None:
        record.update({"status": "error", "error_type": type(error).__name__,
                       "status_code": getattr(error, "status_code", None)})
    if prompt is not None:
        # Logs outlive the request and reach more people. Redact before writing.
        record["prompt_preview"] = redact_pii(prompt)[:200]
    return record
