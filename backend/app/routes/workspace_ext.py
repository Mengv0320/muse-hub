"""Admin-only extended VM workspace endpoints."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.services import workspace_ext_service

router = APIRouter(prefix="/api", tags=["workspace-ext"], dependencies=[Depends(require_admin)])


class VmTextWriteRequest(BaseModel):
    """Body for saving an edited VM text file."""

    path: str = Field(min_length=1, max_length=1024)
    content: str


class VmDirCreateRequest(BaseModel):
    """Body for creating one VM directory."""

    path: str = Field(min_length=1, max_length=1024)


class VmRenameRequest(BaseModel):
    """Body for renaming or moving one VM entry."""

    src_path: str = Field(min_length=1, max_length=1024)
    dst_path: str = Field(min_length=1, max_length=1024)


@router.get("/agents/{agent_id}/vm-files/export")
async def export_vm_path(
    agent_id: int,
    path: str = Query(min_length=1, max_length=1024),
    db: Session = Depends(get_db),
) -> Response:
    """导出虚拟机单个文件或整个文件夹，以 zip 附件形式下载。"""
    data, filename = await workspace_ext_service.export_vm_path(db, agent_id, path)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"}
    return Response(content=data, media_type="application/zip", headers=headers)


@router.get("/agents/{agent_id}/vm-files/read", response_model=Data[dict])
async def read_vm_text(
    agent_id: int,
    path: str = Query(min_length=1, max_length=1024),
    db: Session = Depends(get_db),
) -> dict:
    """读取虚拟机文本/代码/JSON/Markdown 文件内容，用于站内查看与编辑。"""
    return {"data": await workspace_ext_service.read_vm_text(db, agent_id, path)}


@router.put("/agents/{agent_id}/vm-files/write", response_model=Data[dict])
async def write_vm_text(
    agent_id: int,
    payload: VmTextWriteRequest,
    db: Session = Depends(get_db),
) -> dict:
    """保存编辑后的普通工作区文本文件。"""
    result = await workspace_ext_service.write_vm_text(db, agent_id, payload.path, payload.content)
    return {"data": result}


@router.post("/agents/{agent_id}/vm-files/mkdir", response_model=Data[dict])
async def create_vm_dir(
    agent_id: int,
    payload: VmDirCreateRequest,
    db: Session = Depends(get_db),
) -> dict:
    """在当前虚拟机目录下新建子文件夹。"""
    return {"data": await workspace_ext_service.create_vm_dir(db, agent_id, payload.path)}


@router.post("/agents/{agent_id}/vm-files/rename", response_model=Data[dict])
async def rename_vm_path(
    agent_id: int,
    payload: VmRenameRequest,
    db: Session = Depends(get_db),
) -> dict:
    """重命名或同工作区移动虚拟机文件/目录。"""
    result = await workspace_ext_service.move_vm_path(db, agent_id, payload.src_path, payload.dst_path)
    return {"data": result}


@router.get("/agents/{agent_id}/hubctl-status", response_model=Data[dict])
async def get_hubctl_status(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """返回该虚拟机的 hubctl.py 安装与健康状态（仅元数据）。"""
    return {"data": await workspace_ext_service.get_hubctl_status(db, agent_id)}


@router.post("/agents/{agent_id}/hubctl-repair", response_model=Data[dict])
async def repair_hubctl(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """一键重新安装或修复 hubctl.py 与 AGENTS.md 对接说明。"""
    return {"data": await workspace_ext_service.repair_hubctl(db, agent_id)}


__all__ = [
    "router",
    "VmTextWriteRequest",
    "VmDirCreateRequest",
    "VmRenameRequest",
]
