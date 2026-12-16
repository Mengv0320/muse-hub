"""Health probes for direct Meta Muse agents."""

import time

from app.services.error_text import _friendly_error
from app.services.muse_direct.errors import MuseAuthError
from app.services.muse_direct.transport import _session


def probe_health(agent) -> dict:
    """Probe one agent's VM health endpoint and measure latency."""
    started = time.monotonic()
    try:
        with _session(agent, slot="approval") as gateway:
            raw = gateway.call_json("vm.health", body={}, timeout=10)
    except MuseAuthError:
        raise
    except Exception as exc:  # noqa: BLE001 - report per-agent failures
        return {"ok": False, "latency_ms": int((time.monotonic() - started) * 1000),
                "status": "error", "error": _friendly_error(exc)}
    result = raw if isinstance(raw, dict) else {"status": str(raw or "ok")}
    status = str(result.get("status") or "ok")
    return {"ok": status.lower() not in ("error", "down", "offline"),
            "latency_ms": int((time.monotonic() - started) * 1000),
            "status": status, "error": None}


__all__ = [
    "probe_health",
]
