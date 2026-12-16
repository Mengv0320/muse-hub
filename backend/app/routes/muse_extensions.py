"""Admin-only Phase 20f Muse extension endpoints (sessions, nodes, library, content)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.services import library_content_ext_service as content_service
from app.services import muse_ecosystem_service as ecosystem_service
from app.services import session_node_ext_service as node_service

router = APIRouter(prefix="/api", tags=["muse-extensions"], dependencies=[Depends(require_admin)])


class SessionStartRequest(BaseModel):
    """Body for starting a fresh cloud session."""

    origin: str = Field(default="fresh", max_length=32)
    lifecycle: str = Field(default="persistent", max_length=32)


class SessionStateRequest(BaseModel):
    """Body for pin/unpin/archive/unarchive."""

    action: Literal["pin", "unpin", "archive", "unarchive"]


class ConfirmOnlyRequest(BaseModel):
    """Body for confirmation-gated writes."""

    confirm: bool = False


class DeleteMessageRequest(BaseModel):
    """Body for chat.delete_message."""

    message_id: str = Field(min_length=1, max_length=200)
    session_id: str | None = Field(default=None, max_length=200)
    confirm: bool = False


class LinkPreviewRequest(BaseModel):
    """Body for link_preview."""

    url: str = Field(min_length=1, max_length=2048)


class NodeRenameRequest(BaseModel):
    """Body for node.rename."""

    node_id: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=80)


class NodeActionRequest(BaseModel):
    """Body for node heartbeat/disconnect/unpair."""

    action: Literal["heartbeat", "disconnect", "unpair"]
    confirm: bool = False


class SshOperatorRequest(BaseModel):
    """Body for ssh.operator enable/disable."""

    enabled: bool
    confirm: bool = False


class NodeInvokeAckRequest(BaseModel):
    """Body for nodes.invoke_ack."""

    invocation_id: str = Field(min_length=1, max_length=200)
    confirm: bool = False


class NodeInvokeResultRequest(BaseModel):
    """Body for nodes.invoke_result."""

    invocation_id: str = Field(min_length=1, max_length=200)
    result: dict | None = None
    error: str | None = Field(default=None, max_length=2000)
    confirm: bool = False


class NodeSyncRequest(BaseModel):
    """Body for nodes.sync."""

    confirm: bool = False


class SlidesRebuildRequest(BaseModel):
    """Body for artifacts.slides.rebuild."""

    artifact_ref: str = Field(min_length=1, max_length=200)
    confirm: bool = False


class VoiceActiveSaveRequest(BaseModel):
    """Body for voice.active_voice.save."""

    voice_id: str = Field(min_length=1, max_length=200)
    confirm: bool = False


@router.post("/agents/{agent_id}/muse/sessions/start", response_model=Data[dict])
async def start_muse_session(agent_id: int, body: SessionStartRequest,
                             db: Session = Depends(get_db)) -> dict:
    """启动一条新的云端会话。"""
    return {"data": await node_service.start_session(db, agent_id, body.origin, body.lifecycle)}


@router.post("/agents/{agent_id}/muse/sessions/{session_id}/state", response_model=Data[dict])
async def change_muse_session_state(agent_id: int, session_id: str, body: SessionStateRequest,
                                    db: Session = Depends(get_db)) -> dict:
    """置顶/取消置顶/归档/取消归档一条云端会话。"""
    data = await node_service.change_session_state(db, agent_id, session_id, body.action)
    return {"data": data}


@router.post("/agents/{agent_id}/muse/sessions/{session_id}/delete", response_model=Data[dict])
async def delete_muse_session(agent_id: int, session_id: str, body: ConfirmOnlyRequest,
                              db: Session = Depends(get_db)) -> dict:
    """永久删除一条云端会话（需 confirm=true）。"""
    data = await node_service.delete_session(db, agent_id, session_id, body.confirm)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/sessions/{session_id}/history-window", response_model=Data[dict])
async def muse_history_window(agent_id: int, session_id: str, anchor_seq: int = Query(default=0),
                              limit: int = Query(default=20, ge=1, le=100),
                              db: Session = Depends(get_db)) -> dict:
    """按 anchor_seq（必须 > 0）读取一段会话历史窗口。"""
    data = await node_service.history_window(db, agent_id, session_id, anchor_seq, limit)
    return {"data": data}


@router.post("/agents/{agent_id}/muse/chat/delete-message", response_model=Data[dict])
async def delete_muse_chat_message(agent_id: int, body: DeleteMessageRequest,
                                   db: Session = Depends(get_db)) -> dict:
    """删除一条聊天消息（需 confirm=true）。"""
    data = await node_service.delete_message(db, agent_id, body.message_id, body.session_id, body.confirm)
    return {"data": data}


@router.post("/agents/{agent_id}/muse/chat/{thread_id}/seen", response_model=Data[dict])
async def mark_muse_chat_seen(agent_id: int, thread_id: str, db: Session = Depends(get_db)) -> dict:
    """把一个聊天线程标记为已读。"""
    return {"data": await node_service.mark_seen(db, agent_id, thread_id)}


@router.post("/agents/{agent_id}/muse/link-preview", response_model=Data[dict])
async def muse_link_preview(agent_id: int, body: LinkPreviewRequest,
                            db: Session = Depends(get_db)) -> dict:
    """获取一个 http(s) 链接的预览卡片。"""
    return {"data": await node_service.link_preview(db, agent_id, body.url)}


@router.get("/agents/{agent_id}/muse/nodes", response_model=Data[dict])
async def list_muse_nodes(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """列出设备节点。"""
    return {"data": await node_service.list_nodes(db, agent_id)}


@router.post("/agents/{agent_id}/muse/nodes/rename", response_model=Data[dict])
async def rename_muse_node(agent_id: int, body: NodeRenameRequest,
                           db: Session = Depends(get_db)) -> dict:
    """重命名一个设备节点。"""
    return {"data": await node_service.rename_node(db, agent_id, body.node_id, body.name)}


@router.post("/agents/{agent_id}/muse/nodes/{node_id}/action", response_model=Data[dict])
async def act_on_muse_node(agent_id: int, node_id: str, body: NodeActionRequest,
                           db: Session = Depends(get_db)) -> dict:
    """节点 heartbeat / disconnect / unpair（unpair 需 confirm=true）。"""
    data = await node_service.node_action(db, agent_id, node_id, body.action, body.confirm)
    return {"data": data}


@router.post("/agents/{agent_id}/muse/nodes/{node_id}/invoke-ack", response_model=Data[dict])
async def muse_node_invoke_ack(agent_id: int, node_id: str, body: NodeInvokeAckRequest,
                               db: Session = Depends(get_db)) -> dict:
    """设备节点调用确认回执（nodes.invoke_ack，需 confirm=true）。"""
    data = await node_service.nodes_invoke_ack(db, agent_id, node_id, body.invocation_id, body.confirm)
    return {"data": data}


@router.post("/agents/{agent_id}/muse/nodes/{node_id}/invoke-result", response_model=Data[dict])
async def muse_node_invoke_result(agent_id: int, node_id: str, body: NodeInvokeResultRequest,
                                  db: Session = Depends(get_db)) -> dict:
    """设备节点调用结果回执（nodes.invoke_result，需 confirm=true）。"""
    data = await node_service.nodes_invoke_result(
        db, agent_id, node_id, body.invocation_id, body.result, body.error, body.confirm
    )
    return {"data": data}


@router.post("/agents/{agent_id}/muse/nodes/{node_id}/sync", response_model=Data[dict])
async def muse_node_sync(agent_id: int, node_id: str, body: NodeSyncRequest,
                         db: Session = Depends(get_db)) -> dict:
    """设备节点同步回执（nodes.sync，需 confirm=true）。"""
    data = await node_service.nodes_sync(db, agent_id, node_id, body.confirm)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/ssh/operator", response_model=Data[dict])
async def muse_ssh_boundary(agent_id: int) -> dict:
    """返回 ssh_access 的静态协议边界（无读取接口）。"""
    return {"data": node_service.ssh_boundary()}


@router.post("/agents/{agent_id}/muse/ssh/operator", response_model=Data[dict])
async def set_muse_ssh_operator(agent_id: int, body: SshOperatorRequest,
                                db: Session = Depends(get_db)) -> dict:
    """开启或关闭 ssh.operator 边界（开启需 confirm=true）。"""
    data = await node_service.set_ssh_operator(db, agent_id, body.enabled, body.confirm)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/fs/library", response_model=Data[dict])
async def muse_fs_library(agent_id: int, preset: str, limit: int | None = Query(default=None, ge=1, le=200),
                          offset: int | None = Query(default=None, ge=0),
                          db: Session = Depends(get_db)) -> dict:
    """读取文件库三预设之一（media / artifacts / recents）。"""
    return {"data": await content_service.fs_library(db, agent_id, preset, limit, offset)}


@router.get("/agents/{agent_id}/muse/fs/search", response_model=Data[dict])
async def muse_fs_search(agent_id: int, name_contains: str | None = Query(default=None, max_length=120),
                         extension: list[str] | None = Query(default=None),
                         extensions: list[str] | None = Query(default=None),
                         path: str = Query(default=".", max_length=1024),
                         limit: int | None = Query(default=None, ge=1, le=200),
                         offset: int | None = Query(default=None, ge=0),
                         db: Session = Depends(get_db)) -> dict:
    """结构化文件名/后缀搜索（相对路径 + name.contains 对象）。"""
    merged = list(extension or []) + list(extensions or [])
    data = await content_service.fs_search(db, agent_id, path, name_contains, merged or None, limit, offset)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/memory/search", response_model=Data[dict])
async def muse_memory_search(agent_id: int, query: str = Query(min_length=1, max_length=500),
                             db: Session = Depends(get_db)) -> dict:
    """搜索长期记忆片段。"""
    return {"data": await content_service.memory_search(db, agent_id, query)}


@router.get("/agents/{agent_id}/muse/memory/get", response_model=Data[dict])
async def muse_memory_get(agent_id: int, memory_uri: str = Query(min_length=1, max_length=500),
                          db: Session = Depends(get_db)) -> dict:
    """按 memory:// URI 读取一个记忆片段。"""
    return {"data": await content_service.memory_get(db, agent_id, memory_uri)}


@router.post("/agents/{agent_id}/muse/memory/reindex", response_model=Data[dict])
async def muse_memory_reindex(agent_id: int, body: ConfirmOnlyRequest,
                              db: Session = Depends(get_db)) -> dict:
    """重建记忆索引（需 confirm=true）。"""
    return {"data": await content_service.memory_reindex(db, agent_id, body.confirm)}


@router.post("/agents/{agent_id}/muse/memory/consolidate", response_model=Data[dict])
async def muse_memory_consolidate(agent_id: int, body: ConfirmOnlyRequest,
                                  db: Session = Depends(get_db)) -> dict:
    """整合长期记忆（需 confirm=true）。"""
    return {"data": await content_service.memory_consolidate(db, agent_id, body.confirm)}


@router.get("/agents/{agent_id}/muse/connectors", response_model=Data[dict])
async def muse_connectors(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """列出连接器。"""
    return {"data": await content_service.connectors_list(db, agent_id)}


@router.get("/agents/{agent_id}/muse/connectors/{connector_id}/permissions", response_model=Data[dict])
async def muse_connector_permissions(agent_id: int, connector_id: str,
                                     db: Session = Depends(get_db)) -> dict:
    """读取单连接器的权限分组。"""
    return {"data": await content_service.connector_permissions(db, agent_id, connector_id)}


@router.get("/agents/{agent_id}/muse/connectors/{connector_id}/webhooks", response_model=Data[dict])
async def muse_connector_webhooks(agent_id: int, connector_id: str,
                                  db: Session = Depends(get_db)) -> dict:
    """读取单连接器的 Webhook 来源。"""
    return {"data": await content_service.connector_webhooks(db, agent_id, connector_id)}


@router.get("/agents/{agent_id}/muse/connectors/{connector_id}/accounts", response_model=Data[dict])
async def muse_connector_accounts(agent_id: int, connector_id: str,
                                  db: Session = Depends(get_db)) -> dict:
    """读取连接器多账号状态；单账号连接器的 404 归一化为单账号模式。"""
    return {"data": await content_service.connector_accounts(db, agent_id, connector_id)}


@router.get("/agents/{agent_id}/muse/credentials/catalog", response_model=Data[dict])
async def muse_credentials_catalog(agent_id: int, credential_type: str = Query(default="", max_length=100),
                                   cursor: str | None = Query(default=None, max_length=500),
                                   db: Session = Depends(get_db)) -> dict:
    """读取凭据目录（credential_type 必填，如 browser）。"""
    data = await content_service.credentials_catalog(db, agent_id, credential_type, cursor)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/voice/catalog", response_model=Data[dict])
async def muse_voice_catalog(agent_id: int, source: str | None = Query(default=None, max_length=40),
                             query: str | None = Query(default=None, max_length=120),
                             gender: list[str] | None = Query(default=None),
                             accent: list[str] | None = Query(default=None),
                             tone: list[str] | None = Query(default=None),
                             limit: int | None = Query(default=None, ge=1, le=100),
                             offset: int | None = Query(default=None, ge=0),
                             db: Session = Depends(get_db)) -> dict:
    """音色目录搜索与筛选（gender/accent/tone 可多选）。"""
    data = await content_service.voice_catalog(db, agent_id, source, query, gender, accent, tone, limit, offset)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/voice/catalog-filters", response_model=Data[dict])
async def muse_voice_catalog_filters(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """音色筛选选项。"""
    return {"data": await content_service.voice_catalog_filters(db, agent_id)}


@router.get("/agents/{agent_id}/muse/voice/active", response_model=Data[dict])
async def muse_voice_active(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """当前已保存的音色。"""
    return {"data": await content_service.voice_active(db, agent_id)}


@router.post("/agents/{agent_id}/muse/voice/active", response_model=Data[dict])
async def muse_voice_active_save(agent_id: int, body: VoiceActiveSaveRequest,
                                 db: Session = Depends(get_db)) -> dict:
    """保存当前音色（voice.active_voice.save，需 confirm=true）。"""
    data = await content_service.voice_active_save(db, agent_id, body.voice_id, body.confirm)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/voice/custom-voices", response_model=Data[dict])
async def muse_voice_custom_voices(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """自定义音色列表。"""
    return {"data": await content_service.voice_custom_voices(db, agent_id)}


@router.get("/agents/{agent_id}/muse/voice/announcement", response_model=Data[dict])
async def muse_voice_announcement(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """语音公告状态。"""
    return {"data": await content_service.voice_announcement(db, agent_id)}


@router.get("/agents/{agent_id}/muse/feed/status", response_model=Data[dict])
async def muse_feed_status(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """信息流状态摘要。"""
    return {"data": await content_service.feed_status(db, agent_id)}


@router.get("/agents/{agent_id}/muse/feed", response_model=Data[dict])
async def muse_feed_list(agent_id: int, limit: int | None = Query(default=None, ge=1, le=100),
                         cursor: str | None = Query(default=None, max_length=500),
                         db: Session = Depends(get_db)) -> dict:
    """信息流分页读取。"""
    return {"data": await content_service.feed_list(db, agent_id, limit, cursor)}


@router.get("/agents/{agent_id}/muse/feed/search", response_model=Data[dict])
async def muse_feed_search(agent_id: int, q: str | None = Query(default=None, max_length=120),
                           category: str | None = Query(default=None, max_length=60),
                           limit: int | None = Query(default=None, ge=1, le=100),
                           db: Session = Depends(get_db)) -> dict:
    """信息流搜索（q 或 category 至少一个）。"""
    return {"data": await content_service.feed_search(db, agent_id, q, category, limit)}


@router.get("/agents/{agent_id}/muse/feed/units/{unit_id}", response_model=Data[dict])
async def muse_feed_unit(agent_id: int, unit_id: str, db: Session = Depends(get_db)) -> dict:
    """读取单条信息流单元。"""
    return {"data": await content_service.feed_unit(db, agent_id, unit_id)}


@router.get("/agents/{agent_id}/muse/podcasts/feeds", response_model=Data[dict])
async def muse_podcasts_feeds(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """播客订阅列表（只读）。"""
    return {"data": await content_service.podcasts_feeds(db, agent_id)}


@router.get("/agents/{agent_id}/muse/podcasts/episodes", response_model=Data[dict])
async def muse_podcasts_episodes(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """播客单集列表（只读）。"""
    return {"data": await content_service.podcasts_episodes(db, agent_id)}


@router.get("/agents/{agent_id}/muse/podcasts/feed", response_model=Data[dict])
async def muse_podcasts_feed(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """播客 feed 详情（只读）。"""
    return {"data": await content_service.podcasts_feed(db, agent_id)}


@router.get("/agents/{agent_id}/muse/spaces/{slug}/debug/summary", response_model=Data[dict])
async def muse_space_debug_summary(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Space 调试摘要。"""
    return {"data": await content_service.spaces_debug_summary(db, agent_id, slug)}


@router.get("/agents/{agent_id}/muse/spaces/{slug}/debug/log", response_model=Data[dict])
async def muse_space_debug_log(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Space 调试日志。"""
    return {"data": await content_service.spaces_debug_log(db, agent_id, slug)}


@router.get("/agents/{agent_id}/muse/spaces/{slug}/debug/invocations", response_model=Data[dict])
async def muse_space_debug_invocations(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Space 调试调用记录。"""
    return {"data": await content_service.spaces_debug_invocations(db, agent_id, slug)}


@router.post("/agents/{agent_id}/muse/spaces/{slug}/share/template/publish", response_model=Data[dict])
async def muse_space_template_publish(agent_id: int, slug: str, body: ConfirmOnlyRequest,
                                      db: Session = Depends(get_db)) -> dict:
    """发布共享 Space 模板（需 confirm=true）。"""
    return {"data": await content_service.spaces_template_publish(db, agent_id, slug, body.confirm)}


@router.post("/agents/{agent_id}/muse/artifacts/slides/rebuild", response_model=Data[dict])
async def muse_artifacts_slides_rebuild(agent_id: int, body: SlidesRebuildRequest,
                                        db: Session = Depends(get_db)) -> dict:
    """重建一个 artifact 的幻灯片（artifacts.slides.rebuild，需 confirm=true）。"""
    data = await content_service.artifacts_slides_rebuild(db, agent_id, body.artifact_ref, body.confirm)
    return {"data": data}


@router.get("/agents/{agent_id}/muse/ecosystem", response_model=Data[dict])
async def muse_ecosystem_overview(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """读取 Muse 账号生态只读快照（身份 / 钱包 / 公告 / 引导 / 信息流提示词）。"""
    return {"data": await ecosystem_service.ecosystem_overview(db, agent_id)}
