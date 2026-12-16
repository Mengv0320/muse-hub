"""Result safety guardrails: credential redaction and size caps for task output."""

import re

MAX_RESULT_BYTES = 50 * 1024
REDACTED = "[已脱敏凭据]"
_CREDENTIAL_PATTERNS = (
    ("hatch_session", re.compile(r"hatch_sess=[^\s\"'&]+")),
    ("api_key", re.compile(r"sk-[A-Za-z0-9_-]{16,}")),
    ("private_key", re.compile(r"-----BEGIN [^\n]*PRIVATE KEY-----")),
    ("bearer_token", re.compile(r"Bearer [A-Za-z0-9._-]{20,}")),
)


def _truncate_utf8(text: str, limit: int) -> tuple[str, bool]:
    """Cut text to at most the byte limit without splitting a character."""
    encoded = text.encode("utf-8")
    if len(encoded) <= limit:
        return text, False
    return encoded[:limit].decode("utf-8", "ignore"), True


def sanitize_task_result(text: str) -> tuple[str, list[str]]:
    """Redact credential patterns and cap a task result at 50KB.

    Returns the cleaned text plus warning labels for every guardrail that fired.
    """
    raw = text or ""
    labels: list[str] = []
    for label, pattern in _CREDENTIAL_PATTERNS:
        if pattern.search(raw):
            raw = pattern.sub(REDACTED, raw)
            labels.append(label)
    capped, truncated = _truncate_utf8(raw, MAX_RESULT_BYTES)
    if truncated:
        labels.append("truncated_50kb")
    return capped, labels
