"""Unit tests for chunked VM file uploads and resilience."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.services.muse_direct import files as files_mod
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError


class _FakeGateway:
    """In-memory fs.write / fs.stat / fs.delete mock with injectable faults."""

    def __init__(self, fail_hook=None) -> None:
        self.files: dict[str, bytearray] = {}
        self.calls: list[tuple[str, dict]] = []
        self.fail_hook = fail_hook

    def call_json(self, route: str, body: dict | None = None, timeout: int = 60) -> dict:
        payload = dict(body or {})
        self.calls.append((route, payload))
        if self.fail_hook is not None:
            self.fail_hook(route, payload, len(self.calls), self.files)
        path = str(payload.get("path") or "")
        if route == "fs.write":
            raw = base64.b64decode(payload.get("data_base64") or "")
            if payload.get("overwrite") or not payload.get("append"):
                self.files[path] = bytearray(raw)
            else:
                self.files.setdefault(path, bytearray()).extend(raw)
            return {"ok": True, "path": path}
        if route == "fs.stat":
            if path not in self.files:
                raise MuseDirectError("not_found")
            return {"kind": "file", "size": len(self.files[path])}
        if route == "fs.delete":
            self.files.pop(path, None)
            return {"ok": True, "path": path}
        raise AssertionError(f"unexpected route: {route}")


def _patch_sessions(monkeypatch, gateways: list[_FakeGateway], slots: list[str] | None = None):
    idx = {"i": 0}

    @contextmanager
    def _fake_session(_agent, slot: str = "approval"):
        if slots is not None:
            slots.append(slot)
        gw = gateways[min(idx["i"], len(gateways) - 1)]
        idx["i"] += 1
        yield gw

    monkeypatch.setattr(files_mod, "_session", _fake_session)
    monkeypatch.setattr(files_mod.time, "sleep", lambda _s: None)


def test_chunked_upload_reassembles_exact_bytes_and_uses_isolated_slot(tmp_path, monkeypatch):
    payload = bytes(range(256)) * 320  # 81,920 bytes -> 3 chunks (36KB + 36KB + 8KB)
    local = tmp_path / "pic.png"
    local.write_bytes(payload)
    gw = _FakeGateway()
    slots: list[str] = []
    _patch_sessions(monkeypatch, [gw], slots)

    out = files_mod.upload_file_to_vm(SimpleNamespace(id=1), str(local), "pic.png")
    assert out == "workspace/your_files/pic.png"
    assert slots == [files_mod._UPLOAD_SLOT]
    writes = [b for r, b in gw.calls if r == "fs.write"]
    assert len(writes) == 3
    assert writes[0]["overwrite"] is True and writes[0]["append"] is False
    assert all(w["overwrite"] is False and w["append"] is True for w in writes[1:])
    assert all(len(w["data_base64"]) <= 49152 for w in writes)
    assert bytes(gw.files["workspace/your_files/pic.png"]) == payload


def test_boundary_sizes_empty_single_and_oversized(tmp_path, monkeypatch):
    gw = _FakeGateway()
    _patch_sessions(monkeypatch, [gw])
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    assert files_mod.upload_file_to_vm(SimpleNamespace(id=1), str(empty), "empty.txt") == "workspace/your_files/empty.txt"
    assert gw.files["workspace/your_files/empty.txt"] == bytearray()

    exact = tmp_path / "exact.bin"
    exact.write_bytes(b"a" * files_mod._UPLOAD_CHUNK_BYTES)
    assert files_mod.upload_file_to_vm(SimpleNamespace(id=1), str(exact), "exact.bin") == "workspace/your_files/exact.bin"
    assert sum(1 for r, _ in gw.calls if r == "fs.write") == 2

    calls_before = len(gw.calls)
    monkeypatch.setattr(files_mod, "_MAX_UPLOAD_BYTES", 1024)
    big = tmp_path / "big.bin"
    big.write_bytes(b"x" * 1025)
    assert files_mod.upload_file_to_vm(SimpleNamespace(id=1), str(big), "big.bin") is None
    assert len(gw.calls) == calls_before


def test_append_timeout_idempotency_avoids_duplicate_bytes(tmp_path, monkeypatch):
    payload = b"A" * 40000
    local = tmp_path / "dup.bin"
    local.write_bytes(payload)
    state = {"tripped": False}

    def hook(route, body, _n, files):
        if route == "fs.write" and body.get("append") and not state["tripped"]:
            state["tripped"] = True
            raw = base64.b64decode(body["data_base64"])
            files[body["path"]].extend(raw)  # Simulate server wrote chunk before gateway timed out
            raise TimeoutError("gateway read timeout")

    gw = _FakeGateway(fail_hook=hook)
    _patch_sessions(monkeypatch, [gw, gw])
    assert files_mod.upload_file_to_vm(SimpleNamespace(id=1), str(local), "dup.bin") == "workspace/your_files/dup.bin"
    assert bytes(gw.files["workspace/your_files/dup.bin"]) == payload
    assert any(r == "fs.stat" for r, _ in gw.calls)


def test_permanent_error_does_not_retry_and_cleans_partial_file(tmp_path, monkeypatch):
    local = tmp_path / "fail.bin"
    local.write_bytes(b"Z" * 50000)

    def hook(route, body, _n, _files):
        if route == "fs.write" and body.get("append"):
            raise MuseAuthError("cookie expired")

    gw = _FakeGateway(fail_hook=hook)
    _patch_sessions(monkeypatch, [gw, gw])
    assert files_mod.upload_file_to_vm(SimpleNamespace(id=1), str(local), "fail.bin") is None
    assert "workspace/your_files/fail.bin" not in gw.files
    assert sum(1 for r, _ in gw.calls if r == "fs.write") == 2
    assert any(r == "fs.delete" for r, _ in gw.calls)


def test_upload_workspace_bytes_and_path_traversal_guard(monkeypatch):
    gw = _FakeGateway()
    _patch_sessions(monkeypatch, [gw])
    big = b"B" * 80000
    res = files_mod.upload_workspace_bytes(SimpleNamespace(id=1), "shot.png", big, subdir="your_files")
    assert res == {"ok": True, "path": "workspace/your_files/shot.png", "name": "shot.png", "size": 80000}
    assert bytes(gw.files["workspace/your_files/shot.png"]) == big

    assert files_mod.upload_file_to_vm(SimpleNamespace(id=1), "ignored", "../../SOUL.md") is None
    with pytest.raises(MuseDirectError):
        files_mod.upload_workspace_bytes(SimpleNamespace(id=1), "SOUL.md", b"evil")
