"""Regression tests for the remaining docs/09 UX polish (pool cooldown, cloud login limit)."""

import time

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.exceptions import AppError
from app.models import Agent
from app.routes import openai_compat
from app.services import cloud_login_service
from app.services.cloud_login_service import CloudLoginSession
from tests.e2e_support import direct_agent


def test_pool_all_cooling_reports_wait_and_health_hint(client, admin_headers, agent_factory, monkeypatch):
    agent = direct_agent(client, admin_headers, agent_factory, handle=f"ux-cool-{time.time_ns()}"[:30])
    monkeypatch.setattr(openai_compat, "_online_query", lambda: select(Agent).where(Agent.id == agent["id"]))
    openai_compat._POOL_FAILURES.clear()
    openai_compat._POOL_FAILURES[agent["id"]] = time.time()
    try:
        with SessionLocal() as db:
            with pytest.raises(AppError) as excinfo:
                openai_compat._pool_candidates(db)
        detail = str(excinfo.value.detail)
        assert "瞬时失败冷却" in detail
        assert "秒" in detail and "重试" in detail
        assert "健康巡检" in detail
    finally:
        openai_compat._POOL_FAILURES.clear()


def test_cloud_login_concurrency_detail_names_holders():
    active = [
        CloudLoginSession(token=f"t{index}", agent_id=index, handle=handle, display_num=90 + index,
                           vnc_port=5900 + index, cdp_port=9200 + index, status="waiting_login")
        for index, handle in enumerate(["alpha", "beta", "gamma"])
    ]
    detail = cloud_login_service._concurrency_detail(active)
    assert "并发上限（3 个）" in detail
    assert "@alpha" in detail and "@beta" in detail and "@gamma" in detail
    assert "关闭" in detail
