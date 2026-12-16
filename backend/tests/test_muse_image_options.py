"""Tests for extracting image_options candidate images from delta.presentation."""

from __future__ import annotations

from app.services.muse_direct import chat


def _image_options_event(seq: int = 99) -> dict:
    return {
        "seq": seq,
        "event_name": "delta.presentation",
        "role": "assistant",
        "payload": {
            "kind": "image_options",
            "data": {
                "multi_select": False,
                "images": [
                    {"image_id": "id1", "label": "Option 1", "path": "workspace/avatars/opt-1.webp"},
                    {"image_id": "id2", "label": "Option 2", "path": "workspace/avatars/opt-2.webp"},
                    {"image_id": "id3", "label": "Option 3", "path": "workspace/avatars/opt-3.webp"},
                    {"image_id": "id4", "label": "Option 4", "path": "workspace/avatars/opt-4.webp"},
                ],
            },
        },
    }


def test_event_files_extracts_image_options_and_dedupes():
    event = _image_options_event()
    files = chat._event_files(event)
    assert len(files) == 4
    assert [f["path"] for f in files] == [
        "workspace/avatars/opt-1.webp",
        "workspace/avatars/opt-2.webp",
        "workspace/avatars/opt-3.webp",
        "workspace/avatars/opt-4.webp",
    ]
    assert all(f["kind"] == "image" and f["mime"] == "image/webp" for f in files)


def test_await_rich_merges_pre_reply_image_options():
    class _FakeGateway:
        def call_json(self, route: str, body: dict | None = None, timeout: int = 15) -> dict:
            assert route == "chat.history"
            return {
                "session_id": "sess-1",
                "chat_events": [
                    _image_options_event(seq=99),
                    {
                        "seq": 100,
                        "event_name": "message.assistant",
                        "role": "assistant",
                        "message_id": "assistant-msg-100",
                        "display_text": "头像候选做好了，你选一张。",
                        "payload": {
                            "role": "assistant",
                            "status": "completed",
                            "display_text": "头像候选做好了，你选一张。",
                            "message_id": "assistant-msg-100",
                        },
                    },
                ],
            }

    rich = chat._await_rich(_FakeGateway(), baseline=97, scope={"session_id": "sess-1"}, timeout=5.0)
    assert rich["native_message_id"] == "assistant-msg-100"
    assert len(rich["files"]) == 4
    assert rich["files"][0]["label"] == "Option 1"
    assert rich["files"][3]["path"] == "workspace/avatars/opt-4.webp"
