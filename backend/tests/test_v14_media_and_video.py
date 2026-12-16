"""v1.14 media aggregation, VM sniffing and HTTP Range coverage."""

import time
from types import SimpleNamespace

from app.services import muse_direct_client
from app.services.muse_direct import chat as muse_direct_chat
from app.services.muse_direct_runtime import attachments as attachment_stage


def _reply_event(seq: int, text: str, files: list | None = None) -> dict:
    payload = {"display_text": text, "content": text, "status": "done"}
    if files:
        payload["files"] = files
    return {"seq": seq, "event_name": "message.assistant", "payload": payload}


class _HistoryGateway:
    def __init__(self, batches: list[list[dict]]):
        self.batches = batches
        self.calls = 0

    def call_json(self, method, body=None, timeout=15):
        assert method == "chat.history"
        index = min(self.calls, len(self.batches) - 1)
        self.calls += 1
        return {"chat_events": self.batches[index]}


def _muse_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=range-test")


def test_await_rich_collects_trailing_media_files(monkeypatch):
    monkeypatch.setattr(muse_direct_chat, "_is_reply", lambda event, baseline: event["seq"] > baseline)
    trailing = {"seq": 12, "event_name": "tool.result", "payload": {"files": [
        {"path": "your_files/media-generation-demo.mp4", "mime": "video/mp4"},
    ]}}
    gateway = _HistoryGateway([
        [_reply_event(11, "已生成 media-generation-demo.mp4")],
        [_reply_event(11, "已生成 media-generation-demo.mp4"), trailing],
    ])
    rich = muse_direct_chat._await_rich(gateway, 10, {}, 5.0)
    assert rich["text"] == "已生成 media-generation-demo.mp4"
    assert rich["files"][0]["path"] == "your_files/media-generation-demo.mp4"
    assert rich["seq"] == 12
    assert gateway.calls == 2


def test_await_rich_plain_text_returns_without_media_grace(monkeypatch):
    monkeypatch.setattr(muse_direct_chat, "_is_reply", lambda event, baseline: event["seq"] > baseline)
    gateway = _HistoryGateway([[_reply_event(5, "在吗")]])
    started = time.monotonic()
    rich = muse_direct_chat._await_rich(gateway, 4, {}, 5.0)
    assert rich["text"] == "在吗"
    assert gateway.calls == 1
    assert time.monotonic() - started < 0.8


def test_sniff_reply_vm_files_recovers_missing_media(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(muse_direct_client, "list_workspace_files", lambda _agent, subdir: calls.append(subdir) or [
        {"path": "your_files/media-generation-a.mp4", "name": "media-generation-a.mp4"},
        {"path": "your_files/media-generation-b.png", "name": "media-generation-b.png"},
    ])
    agent = SimpleNamespace(id=1, handle="demo")
    found = attachment_stage.sniff_reply_vm_files(
        agent,
        "已生成 media-generation-a.mp4 和 your_files/media-generation-b.png，旧图 media-generation-old.mp4",
        [{"filename": "media-generation-old.mp4"}],
    )
    assert [row["label"] for row in found] == ["media-generation-a.mp4", "media-generation-b.png"]
    assert found[0]["mime"] == "video/mp4"
    assert calls == ["your_files"]


def test_sniff_reply_vm_files_uses_explicit_subdir_pdf(monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(
        attachment_stage.vm_media_ops, "stat_vm_file",
        lambda _agent, ref: seen.append(ref) or {"kind": "file", "size": 8},
    )
    def _unexpected(*_args):
        raise AssertionError("explicit subdir file should not list the top level")
    monkeypatch.setattr(muse_direct_client, "list_workspace_files", _unexpected)
    found = attachment_stage.sniff_reply_vm_files(
        SimpleNamespace(id=1, handle="demo"), "报告见 your_files/reports/final.pdf"
    )
    assert seen == ["your_files/reports/final.pdf"]
    assert found == [{
        "path": "your_files/reports/final.pdf",
        "label": "final.pdf",
        "mime": "application/pdf",
    }]


def test_save_vm_attachments_keeps_twelve_and_dedupes_paths(monkeypatch):
    downloaded: list[str] = []
    monkeypatch.setattr(
        muse_direct_client, "download_vm_file", lambda _agent, ref: downloaded.append(ref) or b"img-bytes"
    )
    agent = SimpleNamespace(id=1, handle="demo")
    unique = [{"path": f"your_files/img-{index}.png"} for index in range(12)]
    assert len(attachment_stage._save_vm_attachments(agent, unique)) == 12
    assert len(downloaded) == 12
    downloaded.clear()
    duplicated = [unique[0], {"path": "your_files/./img-0.png"}, *unique[1:11]]
    assert len(attachment_stage._save_vm_attachments(agent, duplicated)) == 11
    assert downloaded.count("your_files/img-0.png") == 1


def test_vm_file_download_supports_range_206_and_416(client, admin_headers, agent_factory, monkeypatch):
    agent = _muse_agent(agent_factory)
    monkeypatch.setattr(muse_direct_client, "download_workspace_file", lambda _agent, _path: b"0123456789abcdef")
    url = f"/api/agents/{agent['id']}/vm-files/download"
    params = {"path": "your_files/demo.mp4"}
    partial = client.get(url, params=params, headers={**admin_headers, "Range": "bytes=0-9"})
    assert partial.status_code == 206
    assert partial.content == b"0123456789"
    assert partial.headers["content-range"] == "bytes 0-9/16"
    assert partial.headers["accept-ranges"] == "bytes"
    assert "inline" in partial.headers["content-disposition"]
    invalid = client.get(url, params=params, headers={**admin_headers, "Range": "bytes=99-120"})
    assert invalid.status_code == 416
    assert invalid.headers["content-range"] == "bytes */16"
    full = client.get(url, params=params, headers=admin_headers)
    assert full.status_code == 200
    assert full.content == b"0123456789abcdef"
    assert full.headers["accept-ranges"] == "bytes"


def test_stage_trigger_attachments_relays_agent_media_to_hub_inbox(client, admin_headers, agent_factory, monkeypatch):
    agent = _muse_agent(agent_factory)
    upload = client.post(
        "/api/media/upload", headers=admin_headers,
        files={"file": ("teammate-shot.png", b"image-bytes", "image/png")},
    )
    assert upload.status_code == 200, upload.text
    file_id = upload.json()["data"]["file_id"]
    captured: list[tuple[str, str]] = []
    monkeypatch.setattr(
        muse_direct_client, "upload_file_to_vm",
        lambda _agent, local_path, remote_name: captured.append((local_path, remote_name)) or f"workspace/your_files/{remote_name}",
    )
    trigger = SimpleNamespace(
        sender_type="agent",
        meta={"attachments": [{"filename": "teammate-shot.png", "url": f"/api/media/{file_id}"}]},
    )
    lines = attachment_stage._stage_trigger_attachments(SimpleNamespace(id=1, handle="demo"), trigger)
    assert captured and captured[0][1] == "hub_inbox/teammate-shot.png"
    assert "已上传到沙箱" in lines
