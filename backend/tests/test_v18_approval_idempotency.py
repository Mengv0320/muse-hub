"""Fifth round regression: the approve route must be idempotent end to end."""

import contextlib
import threading
import time
from datetime import timedelta

from app.core.db import SessionLocal
from app.models import InteractionRequest, Message
from app.models.base import utcnow
from app.services import firewall_native_service as firewall_service
from app.services.muse_direct import firewall_native as firewall_gateway
from tests.e2e_support import channel, data


class _CountingGateway:
    """Gateway double that counts upstream edit/decide calls and can be slowed down."""

    def __init__(self, delay: float = 0.0) -> None:
        self.calls: list[str] = []
        self.delay = delay
        self.lock = threading.Lock()

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        with self.lock:
            self.calls.append(method)
        if method == "egress.approval.decide" and self.delay:
            time.sleep(self.delay)
        return {"ok": True}

    def decides(self) -> int:
        return sum(1 for call in self.calls if call == "egress.approval.decide")


@contextlib.contextmanager
def _fake_session(gateway):
    yield gateway


def _patch(monkeypatch, fake: _CountingGateway) -> _CountingGateway:
    monkeypatch.setattr(firewall_gateway, "_session", lambda *_a, **_k: _fake_session(fake))
    return fake


def _seed(agent_id: int, channel_id: int, external: str) -> int:
    with SessionLocal() as db:
        message = Message(
            channel_id=channel_id,
            sender_type="agent",
            sender_name="as1",
            msg_type="chat",
            content="待审批外发",
            mentions_json="[]",
            meta_json="{}",
            hop_count=0,
        )
        db.add(message)
        db.flush()
        card = InteractionRequest(
            channel_id=channel_id,
            message_id=message.id,
            agent_id=agent_id,
            kind="muse_native_approval",
            external_approval_id=external,
            choices_json='["allow","deny"]',
            title="外发审批",
            description="等待放行",
            status="pending",
            expires_at=utcnow() + timedelta(hours=1),
        )
        db.add(card)
        db.commit()
        db.refresh(card)
        return card.id


def _card(card_id: int) -> InteractionRequest:
    with SessionLocal() as db:
        return db.get(InteractionRequest, card_id)


def test_repeat_route_submit_decides_upstream_once(agent_factory, admin_headers, client, monkeypatch):
    agent = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")
    group = channel(client, admin_headers, "idem-route")
    card_id = _seed(agent["id"], group["id"], "appr-idem-route")
    fake = _patch(monkeypatch, _CountingGateway())
    url = f"/api/agents/{agent['id']}/approvals/appr-idem-route/edit-decide"

    first = data(client.post(url, json={"subject": "放行主题", "approve": True}, headers=admin_headers))
    second = data(client.post(url, json={"subject": "放行主题", "approve": True}, headers=admin_headers))

    assert first["approved"] is True
    assert second["approved"] is False
    assert second["already_resolved"] is True
    assert fake.decides() == 1
    card = _card(card_id)
    assert card.status == "approved"
    assert card.decision_choice == "allow"


def test_concurrent_approve_decides_upstream_once(agent_factory, admin_headers, client, monkeypatch):
    agent = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")
    group = channel(client, admin_headers, "idem-concurrent")
    card_id = _seed(agent["id"], group["id"], "appr-idem-concurrent")
    fake = _patch(monkeypatch, _CountingGateway(delay=0.4))
    results: list[dict] = []
    results_lock = threading.Lock()

    def submit() -> None:
        with SessionLocal() as db:
            outcome = firewall_service.edit_and_decide(
                db, agent["id"], "appr-idem-concurrent", {"subject": "并发放行"}, True, "admin"
            )
        with results_lock:
            results.append(outcome)

    threads = [threading.Thread(target=submit) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert fake.decides() == 1
    assert sorted(bool(item.get("approved")) for item in results) == [False, True]
    assert (agent["id"], "appr-idem-concurrent") not in firewall_service._DECIDE_IN_FLIGHT
    assert sum(1 for item in results if item.get("already_resolved")) == 1
    assert _card(card_id).status == "approved"


def test_recent_decision_expires_without_another_write(monkeypatch):
    key = (999, "expired")
    monkeypatch.setattr(firewall_service, "_DECIDE_RECENT", {key: time.monotonic() - 601})
    assert not firewall_service._already_decided(key)


def test_save_only_repeat_still_allowed(agent_factory, admin_headers, client, monkeypatch):
    agent = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")
    group = channel(client, admin_headers, "idem-save")
    card_id = _seed(agent["id"], group["id"], "appr-idem-save")
    fake = _patch(monkeypatch, _CountingGateway())
    url = f"/api/agents/{agent['id']}/approvals/appr-idem-save/edit-decide"

    for _ in range(2):
        outcome = data(client.post(url, json={"subject": "只保存", "approve": False}, headers=admin_headers))
        assert outcome["saved"] is True and outcome["approved"] is False

    assert fake.calls == ["egress.approval.edit_message", "egress.approval.edit_message"]
    assert _card(card_id).status == "pending"
