"""Low-level Meta Muse calls for Phase 20f: library, memory, connectors, content."""

from __future__ import annotations

from typing import Any

from app.services.muse_direct.transport import _session

FS_PRESETS = ("media", "artifacts", "recents")
_APPROVAL_SLOT = "approval"


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _call(agent, method: str, **kwargs: Any) -> dict:
    """Open one gateway session, call one method and keep the dict payload."""
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json(method, timeout=20, **kwargs)
    return _as_dict(raw)


def fs_library(agent, preset: str, limit: int | None = None, offset: int | None = None) -> dict:
    """Read one of the three fs.library presets."""
    body: dict[str, Any] = {"preset": preset}
    if limit is not None:
        body["limit"] = limit
    if offset is not None:
        body["offset"] = offset
    return _call(agent, "fs.library", body=body)


def fs_search(
    agent,
    path: str,
    name_contains: str | None = None,
    extensions: list[str] | None = None,
    limit: int | None = None,
    offset: int | None = None,
) -> dict:
    """Read a structured fs.search page; ``name`` must be an object."""
    body: dict[str, Any] = {"path": path}
    if name_contains:
        body["name"] = {"contains": name_contains}
    if extensions:
        body["extensions"] = extensions
    if limit is not None:
        body["limit"] = limit
    if offset is not None:
        body["offset"] = offset
    return _call(agent, "fs.search", body=body)


def memory_search(agent, query: str) -> dict:
    """Search long-term memory chunks."""
    return _call(agent, "memory.search", body={"query": query})


def memory_get(agent, memory_uri: str) -> dict:
    """Read one memory chunk by its memory:// URI."""
    return _call(agent, "memory.get", body={"memory_uri": memory_uri})


def memory_reindex(agent) -> dict:
    """Trigger a memory index rebuild (service layer confirms first)."""
    return _call(agent, "memory.reindex", body={})


def memory_consolidate(agent) -> dict:
    """Trigger memory consolidation (service layer confirms first)."""
    return _call(agent, "memory.consolidate", body={})


def connectors_list(agent) -> dict:
    """List every connector bound to the Muse account."""
    return _call(agent, "connectors.list")


def connector_permissions(agent, connector_id: str) -> dict:
    """Read permission sections for one connector."""
    return _call(agent, "connectors.permissions", path_params={"id": connector_id})


def connector_webhooks(agent, connector_id: str) -> dict:
    """Read webhook sources for one connector."""
    return _call(agent, "connectors.webhooks", path_params={"id": connector_id})


def connector_accounts(agent, connector_id: str) -> dict:
    """Read multi-account detail; single-account connectors answer 404."""
    return _call(agent, "connectors.accounts", path_params={"id": connector_id})


def credentials_catalog(agent, credential_type: str, cursor: str | None = None) -> dict:
    """Read the credentials catalog for one credential type."""
    query: dict[str, Any] = {"credential_type": credential_type}
    if cursor:
        query["cursor"] = cursor
    return _call(agent, "credentials.catalog", query=query)


def voice_catalog(agent, query: dict[str, Any]) -> dict:
    """Search the voice catalog with a prebuilt query dict."""
    return _call(agent, "voice.catalog", query=query)


def voice_catalog_filters(agent) -> dict:
    """Read the voice catalog filter options."""
    return _call(agent, "voice.catalog_filters")


def voice_active(agent) -> dict:
    """Read the currently stored voice."""
    return _call(agent, "voice.active_voice")


def voice_custom_voices(agent) -> dict:
    """List custom voices."""
    return _call(agent, "voice.custom_voices.list")


def voice_announcement(agent) -> dict:
    """Read the voice announcement banner state."""
    return _call(agent, "voice.announcement")


def feed_status(agent) -> dict:
    """Read the feed status summary."""
    return _call(agent, "feed.status")


def feed_list(agent, limit: int | None = None, cursor: str | None = None) -> dict:
    """Read one page of the information feed."""
    query: dict[str, Any] = {}
    if limit is not None:
        query["limit"] = limit
    if cursor:
        query["cursor"] = cursor
    return _call(agent, "feed.list", query=query)


def feed_search(
    agent,
    q: str | None = None,
    category: str | None = None,
    limit: int | None = None,
) -> dict:
    """Search the feed; at least one of q/category is required upstream."""
    query: dict[str, Any] = {}
    if q:
        query["q"] = q
    if category:
        query["category"] = category
    if limit is not None:
        query["limit"] = limit
    return _call(agent, "feed.search", query=query)


def feed_unit(agent, unit_id: str) -> dict:
    """Read one feed unit."""
    return _call(agent, "feed.unit", path_params={"unit_id": unit_id})


def podcasts_feeds(agent) -> dict:
    """List subscribed podcast feeds."""
    return _call(agent, "podcasts.feeds.list")


def podcasts_episodes(agent) -> dict:
    """List podcast episodes."""
    return _call(agent, "podcasts.episodes.list")


def podcasts_feed(agent) -> dict:
    """Read the podcast feed detail (no id => upstream returns feed: null)."""
    return _call(agent, "podcasts.feed.get")


def spaces_debug_summary(agent, slug: str) -> dict:
    """Read a Space debug summary."""
    return _call(agent, "spaces.debug.summary", path_params={"slug": slug})


def spaces_debug_log(agent, slug: str) -> dict:
    """Read a Space debug log."""
    return _call(agent, "spaces.debug.log", path_params={"slug": slug})


def spaces_debug_invocations(agent, slug: str) -> dict:
    """Read a Space debug invocation list."""
    return _call(agent, "spaces.debug.invocations", path_params={"slug": slug})


def spaces_share_template_publish(agent, slug: str) -> dict:
    """Publish a shared Space template (service layer confirms first)."""
    return _call(agent, "spaces.share.template.publish", path_params={"slug": slug}, body={})


def voice_active_save(agent, voice_id: str) -> dict:
    """Save the active voice via voice.active_voice.save."""
    return _call(agent, "voice.active_voice.save", body={"voice_id": voice_id})


def artifacts_slides_rebuild(agent, artifact_ref: str) -> dict:
    """Rebuild the slides of one artifact (routes.json timeout 180000ms).

    [未真机验证] body 仅使用 artifacts.list 响应确认的 artifact_ref 键；
    上游是否要求其它字段待实测确认。
    """
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json(
            "artifacts.slides.rebuild", body={"artifact_ref": artifact_ref}, timeout=180
        )
    return _as_dict(raw)


def identity(agent) -> dict:
    """Read the account-level Muse identity."""
    return _call(agent, "identity")


def wallet(agent) -> dict:
    """Read the account wallet payment methods."""
    return _call(agent, "wallet.get")


def announcements(agent) -> dict:
    """Read account announcements (upstream may return null)."""
    return _call(agent, "announcements.get")


def onboarding_state(agent) -> dict:
    """Read the onboarding state."""
    return _call(agent, "onboarding.state")


def onboarding_questions(agent) -> dict:
    """Read the onboarding question cards."""
    return _call(agent, "onboarding.questions")


def onboarding_tasks(agent) -> dict:
    """Read the onboarding starter task suggestions."""
    return _call(agent, "onboarding.tasks")


def onboarding_variants(agent) -> dict:
    """Read the onboarding variant names."""
    return _call(agent, "onboarding.variants")


def onboarding_identity(agent) -> dict:
    """Read onboarding name/vibe/avatar options (very large upstream payload)."""
    return _call(agent, "onboarding.identity")


def feed_prompt_get(agent) -> dict:
    """Read the current feed prompt."""
    return _call(agent, "feed.prompt.get")
