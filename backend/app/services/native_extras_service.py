"""Aggregation and error translation for Muse native extra features."""

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.services import workspace_service
from app.services.error_text import _friendly_error
from app.services.muse_direct import native_extras
from app.services.muse_direct.errors import MuseDirectError


def _guard(action: str, func, *args):
    """Translate gateway and validation failures into a user-facing AppError."""
    try:
        return func(*args)
    except AppError:
        raise
    except MuseDirectError as exc:
        raise AppError(f"{action}失败：{_friendly_error(exc)}", 502) from exc
    except ValueError as exc:
        raise AppError(f"{action}失败：{exc}", 400) from exc
    except Exception as exc:  # noqa: BLE001 - translated, never echoed raw
        raise AppError(f"{action}失败：{_friendly_error(exc)}", 502) from exc


def get_email_settings(db: Session, agent_id: int) -> dict:
    """Read mailbox settings and the authorized-owner list."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard(
        "读取邮箱设置",
        lambda: {
            "settings": native_extras.get_email_settings(agent),
            "owners": native_extras.list_email_owners(agent),
        },
    )


def update_email_settings(db: Session, agent_id: int, changes: dict) -> dict:
    """Persist mailbox settings edited from the inbox drawer."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("保存邮箱设置", native_extras.update_email_settings, agent, changes)


def revoke_email_owner(db: Session, agent_id: int, owner_id: str) -> dict:
    """Revoke one authorized mailbox owner."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("撤销邮箱授权", native_extras.revoke_email_owner, agent, owner_id)


def delete_email_message(db: Session, agent_id: int, message_id: str) -> dict:
    """Delete one email message."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("删除邮件", native_extras.delete_email_message, agent, message_id)


def download_email_attachment(
    db: Session, agent_id: int, message_id: str, index: int
) -> tuple[bytes, str, str]:
    """Download one message attachment as bytes plus response metadata."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard(
        "下载邮件附件",
        native_extras.download_email_attachment,
        agent,
        message_id,
        index,
    )


def get_device_voice(db: Session, agent_id: int) -> dict:
    """Aggregate paired devices and the voice profile in one payload."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard(
        "读取设备与音色",
        lambda: {
            "nodes": native_extras.list_paired_nodes(agent),
            "voice": native_extras.get_voice_profile(agent),
        },
    )


def set_voice(db: Session, agent_id: int, voice_id: str) -> dict:
    """Switch the agent's active Muse voice."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("切换音色", native_extras.set_active_voice, agent, voice_id)


def clear_browser_cookies(db: Session, agent_id: int) -> dict:
    """Clear the cloud browser's cookie jar for one agent."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("清空浏览器 Cookie", native_extras.clear_browser_cookies, agent)


def refresh_browser_environment(db: Session, agent_id: int, task_id: str) -> dict:
    """Refresh one browser task's environment."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard(
        "刷新浏览器环境",
        native_extras.refresh_browser_environment,
        agent,
        task_id,
    )
