"""IDENTITY.md frontmatter contract expected by the official Muse identity endpoint."""

from types import SimpleNamespace

import yaml

from app.services.workspace_service import _compose_identity


def _agent(**overrides):
    base = {"display_name": "1211", "handle": "as1"}
    base.update(overrides)
    return SimpleNamespace(**base)


def _frontmatter(text: str) -> dict:
    assert text.startswith("---\n")
    block = text.split("---\n", 2)[1]
    return yaml.safe_load(block)


def test_compose_identity_writes_parseable_frontmatter():
    text = _compose_identity(_agent(), "1211", "coordinator", "负责拆解任务。补充说明。", "团队总管")

    meta = _frontmatter(text)
    assert meta["name"] == "1211"
    assert meta["creature"] == "coordinator"
    assert meta["tagline"] == "团队总管"
    assert meta["description"] == "负责拆解任务"
    assert meta["vibe"] == "Warm and friendly"


def test_compose_identity_keeps_body_after_frontmatter():
    text = _compose_identity(_agent(), "1211", "coordinator", "", "")

    meta = _frontmatter(text)
    assert meta["description"] == "1211（coordinator）"
    assert meta["tagline"] == "1211 · coordinator"
    assert "# 1211" in text
    assert "- Handle: @as1" in text


def test_compose_identity_escapes_yaml_specials():
    text = _compose_identity(
        _agent(display_name='a: b # "c"'), 'a: b # "c"', "worker", "", "tag: with # hash",
    )

    meta = _frontmatter(text)
    assert meta["name"] == 'a: b # "c"'
    assert meta["tagline"] == "tag: with # hash"


def test_compose_identity_falls_back_to_label_when_display_name_missing():
    text = _compose_identity(_agent(display_name=""), "fallback-name", "worker", "", "")

    assert _frontmatter(text)["name"] == "fallback-name"
