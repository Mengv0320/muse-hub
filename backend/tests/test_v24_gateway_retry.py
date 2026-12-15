"""Regression tests for wrapped GatewayError classification and retry."""

from contextlib import contextmanager

from muse_cli.gateway import GatewayError

from app.services.error_text import _friendly_error, is_transient_error
from app.services.muse_direct import fleet_control
from app.services.muse_direct.errors import MuseDirectError


def _wrapped(status: int) -> MuseDirectError:
    try:
        raise GatewayError(status, "failed")
    except GatewayError as error:
        wrapped = MuseDirectError("Meta Muse 通信失败")
        wrapped.__cause__ = error
        return wrapped


def test_gateway_status_is_classified_through_muse_direct_wrapper():
    assert "暂时不可用" in _friendly_error(_wrapped(502))
    assert "限流" in _friendly_error(_wrapped(429))
    assert "MuseDirectError" not in _friendly_error(_wrapped(500))


def test_transient_detection_walks_the_wrapped_cause_chain():
    assert is_transient_error(_wrapped(502)) is True
    assert is_transient_error(_wrapped(429)) is True
    assert is_transient_error(_wrapped(403)) is False


def test_egress_call_retries_once_after_wrapped_gateway_error():
    calls = []

    class FakeGateway:
        def call_json(self, method, body=None, timeout=None):
            return {"ok": True}

    @contextmanager
    def fake_session(_agent, slot=None):
        calls.append(slot)
        if len(calls) == 1:
            raise _wrapped(502)
        yield FakeGateway()

    original = fleet_control._session
    fleet_control._session = fake_session
    try:
        assert fleet_control._egress_call(object(), "egress.permissions") == {"ok": True}
    finally:
        fleet_control._session = original
    assert len(calls) == 2
