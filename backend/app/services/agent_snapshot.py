"""Detached read-only snapshots for gateway worker threads."""

from types import SimpleNamespace

from app.models.agents import Agent


def snapshot_agent(agent: Agent) -> SimpleNamespace:
    """Copy fields gateway workers may read outside the request thread."""
    return SimpleNamespace(
        id=getattr(agent, "id", None),
        handle=getattr(agent, "handle", None),
        display_name=getattr(agent, "display_name", None),
        muse_cookie_enc=getattr(agent, "muse_cookie_enc", None),
        muse_proxy_url=getattr(agent, "muse_proxy_url", None),
        muse_session_id=getattr(agent, "muse_session_id", None),
    )
