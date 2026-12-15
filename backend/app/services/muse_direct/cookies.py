"""Cookie normalization helpers for direct Meta Muse transport."""

import json

from app.services.muse_direct.errors import MuseAuthError


def _parse_json_cookies(raw: str) -> str | None:
    """Parse JSON dict or Cookie-Editor array into a Cookie header string."""
    try:
        parsed = json.loads(raw)
    except ValueError:
        return None
    if isinstance(parsed, dict):
        src = parsed.get("cookies") if isinstance(parsed.get("cookies"), dict) else parsed
        pairs = [f"{k}={v}" for k, v in src.items() if k and v is not None]
        return "; ".join(pairs) if pairs else None
    if isinstance(parsed, list):
        pairs = [
            f"{item['name']}={item['value']}"
            for item in parsed
            if isinstance(item, dict) and item.get("name") and item.get("value") is not None
        ]
        return "; ".join(pairs) if pairs else None
    return None

def normalize_cookies(raw: str) -> str:
    """Normalize bare hatch_sess, Cookie header, JSON, or Netscape jar to k=v pairs."""
    text = (raw or "").strip()
    if text.lower().startswith("cookie:"):
        text = text.split(":", 1)[1].strip()
    if not text:
        raise MuseAuthError("该智能体尚未配置 Muse Cookie")
    if text[0] in "{[":
        parsed = _parse_json_cookies(text)
        if parsed:
            return parsed
    jar_pairs = []
    for line in text.splitlines():
        cleaned = line.removeprefix("#HttpOnly_").strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        cols = cleaned.split("\t")
        if len(cols) >= 7 and cols[0].lower() in ("muse.ai", ".muse.ai"):
            jar_pairs.append(f"{cols[5]}={cols[6]}")
    if jar_pairs:
        return "; ".join(jar_pairs)
    single = " ".join(text.split())
    if "=" not in single and ";" not in single:
        return f"hatch_sess={single}"
    return single


__all__ = [
    "_parse_json_cookies",
    "normalize_cookies",
]
