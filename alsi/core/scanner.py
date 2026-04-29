"""
Scanner — 文件发现与排序模块 (Branch-01)

职责:
    - 递归扫描目录，发现所有 .mkv 文件
    - 自然排序 (ep01, ep02, ..., ep10)
    - 文件类型初步判断 (mkv / zip / 7z / 目录)
    - 即时触发模式 — 扫描结果实时推送到结构化日志
"""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Optional

from ..agent import TaskContext, ALSIAgent


def natural_sort_key(path: Path) -> list:
    """自然排序键 — 'ep10' 排在 'ep2' 之后"""
    filename = path.stem
    return [
        int(text) if text.isdigit() else text.lower()
        for text in re.split(r"(\d+)", filename)
    ]


class FileScanner:
    """文件扫描器 — 发现、分类、排序"""

    def __init__(self, agent: ALSIAgent):
        self._agent = agent
        self._supported_extensions = {".mkv", ".zip", ".7z"}

    async def discover(self, ctx: TaskContext) -> list[Path]:
        """发现所有待处理文件

        根据 source_path 类型(文件/目录)执行不同的发现策略:
          - 文件: 直接返回
          - 目录: 递归扫描
        """
        src = ctx.source_path

        if src.is_file():
            files = [src]
        else:
            files = []
            loop = asyncio.get_event_loop()
            all_files = await loop.run_in_executor(None, self._scan_directory, src)
            files.extend(all_files)

        # 自然排序
        files.sort(key=natural_sort_key)

        # 推送发现事件
        for f in files:
            await self._agent._emit("on_file_discovered", path=f, ctx=ctx)

        return files

    def _scan_directory(self, directory: Path) -> list[Path]:
        """递归扫描目录 (同步，在 executor 中运行)"""
        results = []
        try:
            for entry in directory.rglob("*"):
                if entry.is_file() and entry.suffix.lower() in self._supported_extensions:
                    results.append(entry)
        except PermissionError:
            pass  # 跳过无权限目录
        return results

    def classify(self, path: Path) -> str:
        """分类文件类型"""
        suffix = path.suffix.lower()
        if suffix == ".mkv":
            return "mkv"
        elif suffix == ".zip":
            return "zip"
        elif suffix == ".7z":
            return "7z"
        return "unknown"
