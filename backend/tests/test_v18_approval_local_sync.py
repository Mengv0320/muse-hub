"""Fourth round regression: edit-and-approve must mirror the local approval state."""

import contextlib
from datetime import timedelta

from app.core.db import SessionLocal
from app.models import Agent, AgentRun, InteractionRequest, Message, Task
from app.models.base import utcnow
from app.services import firewall_native_service as firewall_service
from app.services import interaction_service
from app.services.muse_direct import firewall_native as firewall_gateway
from tests.e2e_support import channel


class _Fake:
    """Gateway double that records route names and can fail the decision call."""

    def __init__(self, decision_error: Exception | None = None) -> None:
        self.calls: list[str] = []
        self.decision_error = decision_error

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        self.calls.append(method)
        if method == "egress.approval.decide" and self.decision_error is not None:
            raise self.decision_error
        return {"ok": True}


@contextlib.contextmanager
def _fake_session(gateway):
    yield gateway


def _patch(monkeypatch, fake: _Fake) -> _Fake:
    monkeypatch.setattr(firewall_gateway, "_session", lambda *_a, **_k: _fake_session(fake))
    return fake


def _seed(agent_id: int, channel_id: int, external: str = "appr-sync-1", task_id: int | None = None) -> int:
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
            task_id=task_id,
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


def _direct_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")


def test_approve_marks_card_and_agent_locally(agent_factory, admin_headers, client, monkeypatch):
    agent = _direct_agent(agent_factory)
    group = channel(client, admin_headers, "sync-ok")
    card_id = _seed(agent["id"], group["id"])
    fake = _patch(monkeypatch, _Fake())
    with SessionLocal() as db:
        result = firewall_service.edit_and_decide(
            db, agent["id"], "appr-sync-1", {"subject": "放行主题"}, True, "admin"
        )
    assert result["approved"] is True
    assert result["local_interaction_id"] == card_id
    card = _card(card_id)
    assert (card.status, card.decision_choice, card.resolved_by) == ("approved", "allow", "admin")
    assert card.resolved_at is not None
    with SessionLocal() as db:
        assert db.get(Agent, agent["id"]).status == "idle"
    assert fake.calls == ["egress.approval.edit_message", "egress.approval.decide"]


def test_save_only_keeps_card_pending(agent_factory, admin_headers, client, monkeypatch):
    agent = _direct_agent(agent_factory)
    group = channel(client, admin_headers, "sync-save")
    card_id = _seed(agent["id"], group["id"], external="appr-sync-save")
    _patch(monkeypatch, _Fake())
    with SessionLocal() as db:
        result = firewall_service.edit_and_decide(
            db, agent["id"], "appr-sync-save", {"subject": "只保存"}, False, "admin"
        )
    assert result["saved"] is True and result["approved"] is False
    assert result["local_interaction_id"] is None
    assert _card(card_id).status == "pending"


def test_upstream_decision_error_keeps_card_pending(agent_factory, admin_headers, client, monkeypatch):
    agent = _direct_agent(agent_factory)
    group = channel(client, admin_headers, "sync-fail")
    card_id = _seed(agent["id"], group["id"], external="appr-sync-fail")
    _patch(monkeypatch, _Fake(decision_error=RuntimeError("decision rejected upstream")))
    with SessionLocal() as db:
        result = firewall_service.edit_and_decide(
            db, agent["id"], "appr-sync-fail", {"subject": "放行主题"}, True, "admin"
        )
    assert result["approved"] is False
    assert result["decision_error"]
    assert result["local_interaction_id"] is None
    assert _card(card_id).status == "pending"


def test_repeat_completion_is_noop(agent_factory, admin_headers, client):
    agent = _direct_agent(agent_factory)
    group = channel(client, admin_headers, "sync-repeat")
    card_id = _seed(agent["id"], group["id"], external="appr-sync-repeat")
    with SessionLocal() as db:
        first = interaction_service.complete_native_approval(db, agent["id"], "appr-sync-repeat", "admin")
        second = interaction_service.complete_native_approval(db, agent["id"], "appr-sync-repeat", "admin")
    assert first is not None and second is None
    assert _card(card_id).status == "approved"


def test_approve_restores_task_and_run(agent_factory, admin_headers, client, monkeypatch):
    agent = _direct_agent(agent_factory)
    group = channel(client, admin_headers, "sync-task")
    with SessionLocal() as db:
        task = Task(
            channel_id=group["id"],
            title="外发任务",
            instruction="发送周报",
            status="waiting_human",
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        message = Message(
            channel_id=group["id"],
            sender_type="agent",
            sender_name="as1",
            msg_type="chat",
            content="触发",
            mentions_json="[]",
            meta_json="{}",
            hop_count=0,
        )
        db.add(message)
        db.flush()
        run = AgentRun(
            channel_id=group["id"],
            trigger_message_id=message.id,
            task_id=task.id,
            agent_id=agent["id"],
            trigger_type="mention",
            status="waiting_approval",
            hop_count=0,
            started_at=utcnow(),
        )
        db.add(run)
        db.commit()
        task_id, run_id = task.id, run.id
    card_id = _seed(agent["id"], group["id"], external="appr-sync-task", task_id=task_id)
    _patch(monkeypatch, _Fake())
    with SessionLocal() as db:
        result = firewall_service.edit_and_decide(
            db, agent["id"], "appr-sync-task", {"subject": "放行主题"}, True, "admin"
        )
    assert result["local_interaction_id"] == card_id
    with SessionLocal() as db:
        assert db.get(Task, task_id).status == "running"
        assert db.get(AgentRun, run_id).status == "running"
        assert db.get(Agent, agent["id"]).status == "working"
