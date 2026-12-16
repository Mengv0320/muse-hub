"""Read-only Muse account ecosystem snapshot: identity, wallet, onboarding, feed prompt."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.services import library_content_ext_service as content_service
from app.services.muse_direct import library_content_ext as low
from app.services.workspace_service import get_direct_agent

_SECTIONS: tuple[tuple[str, Callable[..., dict]], ...] = (
    ("identity", low.identity),
    ("wallet", low.wallet),
    ("announcements", low.announcements),
    ("onboarding_state", low.onboarding_state),
    ("onboarding_questions", low.onboarding_questions),
    ("onboarding_tasks", low.onboarding_tasks),
    ("onboarding_variants", low.onboarding_variants),
    ("onboarding_identity", low.onboarding_identity),
    ("feed_prompt", low.feed_prompt_get),
)


def _summarize_onboarding_identity(raw: dict) -> dict:
    """Keep the useful option names but drop the 482-entry avatar URL catalogue."""
    raw = raw if isinstance(raw, dict) else {}
    avatars = raw.get("avatars") if isinstance(raw.get("avatars"), list) else []
    return {
        "assistant_names": raw.get("assistant_names") if isinstance(raw.get("assistant_names"), list) else [],
        "vibes": raw.get("vibes") if isinstance(raw.get("vibes"), list) else [],
        "vibe_options": raw.get("vibe_options") if isinstance(raw.get("vibe_options"), list) else [],
        "avatar_count": len(avatars),
    }


def _shape(name: str, raw: Any) -> Any:
    if name == "onboarding_identity":
        return _summarize_onboarding_identity(raw)
    return raw


async def _capture(name: str, func: Callable, agent) -> tuple[str, Any, str | None]:
    try:
        raw = await content_service._run(func, agent)
    except Exception as exc:  # noqa: BLE001 - each section degrades independently
        return name, None, str(exc)
    return name, _shape(name, raw), None


async def ecosystem_overview(db: Session, agent_id: int) -> dict:
    """Fetch every ecosystem section concurrently; report partial failures per section."""
    agent = get_direct_agent(db, agent_id)
    results = await asyncio.gather(*(_capture(name, func, agent) for name, func in _SECTIONS))
    data: dict[str, Any] = {"agent_id": agent_id}
    errors: dict[str, str] = {}
    for name, value, error in results:
        if error is None:
            data[name] = value
        else:
            errors[name] = error
    data["errors"] = errors
    return data
