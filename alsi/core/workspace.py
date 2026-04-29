"""
Workspace Manager — 临时工作区生命周期管理

职责:
    - 创建/清理 temp_workspace
    - 磁盘空间预检
    - 路径解析与规范化
    - 支持自动清理和保留两种模式
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Optional

from ..agent import TaskContext, ALSIAgent


class WorkspaceManager:
    """工作区管理器"""

    def __init__(self, agent: ALSIAgent):
        self._agent = agent
        self._ctx: Optional[TaskContext] = None

    async def prepare(self, ctx: TaskContext) -> Path:
        """准备工作区目录"""
        self._ctx = ctx
        ws = ctx.workspace_dir

        # 清理旧工作区
        if ws.exists():
            shutil.rmtree(ws, ignore_errors=True)

        ws.mkdir(parents=True, exist_ok=True)
        return ws

    async def check_disk_space(self, ctx: TaskContext, required_gb: float = 10.0) -> bool:
        """检查磁盘空间是否足够"""
        ws = ctx.workspace_dir
        try:
            usage = shutil.disk_usage(ws.parent if ws.exists() else ws)
            free_gb = usage.free / (1024 ** 3)
            if free_gb < required_gb:
                ctx.errors.append({
                    "type": "disk_space",
                    "required_gb": required_gb,
                    "available_gb": round(free_gb, 2),
                    "ts": time.time(),
                })
                return False
            return True
        except Exception:
            return True  # 无法检测时默认放行

    async def cleanup(self, ctx: TaskContext) -> None:
        """清理工作区"""
        keep = ctx.config.get("workspace", {}).get("cleanup", True)
        if keep:
            ws = ctx.workspace_dir
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)

    async def resolve_path(self, path: str | Path) -> Path:
        """解析并规范化路径"""
        return Path(path).resolve()

    def get_stats(self, ctx: TaskContext) -> dict:
        """获取工作区统计信息"""
        ws = ctx.workspace_dir
        if not ws.exists():
            return {"exists": False}
        files = list(ws.iterdir())
        mkv_files = [f for f in files if f.suffix.lower() == ".mkv"]
        total_size = sum(f.stat().st_size for f in files if f.is_file())
        return {
            "exists": True,
            "path": str(ws),
            "total_files": len(files),
            "mkv_files": len(mkv_files),
            "total_size_bytes": total_size,
            "total_size_gb": round(total_size / (1024 ** 3), 3),
        }
