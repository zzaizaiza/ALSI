"""
Structured Logger — 结构化日志系统 (JSON Lines)

设计:
    - 输出格式: JSON Lines (.jsonl)
    - 每条日志独立一行，机器可读
    - 支持实时流式输出 (可被 Bot 或其他进程订阅)
    - 事件类型: file_scanned, extraction_start, extraction_done,
                consistency_conflict, error, warning, state_change

用途:
    - Bot 实时播报
    - 任务溯源与调试
    - AI Agent 逻辑分析与记忆
"""

from __future__ import annotations

import json
import time
import traceback
from pathlib import Path
from typing import Any, Optional


class StructuredLogger:
    """结构化日志记录器"""

    def __init__(self, config: Optional[dict] = None):
        self._config = config or {}
        self._log_path: Optional[Path] = None
        self._session_start: float = time.time()
        self._entries: list[dict] = []

        # 配置日志路径
        log_path = self._config.get("logging", {}).get("output", "./session_log.jsonl")
        self._log_path = Path(log_path).resolve()

    def _write(self, event: dict) -> None:
        """写入一条日志 (内存 + 文件)"""
        entry = {
            "ts": time.time(),
            "session_elapsed": round(time.time() - self._session_start, 3),
            **event,
        }
        self._entries.append(entry)

        # 写入文件
        if self._log_path:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def log(self, event: str, **data) -> None:
        """通用日志记录"""
        self._write({"event": event, **data})

    def info(self, message: str, **extra) -> None:
        """信息日志"""
        self._write({"event": "info", "message": message, **extra})

    def warning(self, message: str, **extra) -> None:
        """警告日志"""
        self._write({"event": "warning", "message": message, **extra})

    def error(self, message: str, exception: Optional[Exception] = None, **extra) -> None:
        """错误日志"""
        entry = {"event": "error", "message": message, **extra}
        if exception:
            entry["exception"] = str(exception)
            entry["traceback"] = "".join(
                traceback.format_exception(type(exception), exception, exception.__traceback__)
            )
        self._write(entry)

    # ── Agent 事件钩子 ──────────────────────────────────

    async def on_state_change(self, old: Any, new: Any, ctx: Any) -> None:
        """Agent 状态变更"""
        self._write({
            "event": "state_change",
            "old_state": old.value if old else None,
            "new_state": new.value,
        })

    async def on_file_discovered(self, path: Path, ctx: Any) -> None:
        """文件发现事件"""
        try:
            size = path.stat().st_size
        except OSError:
            size = -1
        self._write({
            "event": "file_discovered",
            "path": str(path.resolve()),
            "filename": path.name,
            "size_bytes": size,
            "size_mb": round(size / (1024 * 1024), 2) if size > 0 else -1,
        })

    async def on_extraction_done(self, **data) -> None:
        """解压完成事件"""
        self._write({"event": "extraction_done", **data})

    async def on_error(self, **data) -> None:
        """错误事件"""
        self._write({"event": "error", **data})

    # ── 查询方法 ────────────────────────────────────────

    def get_entries(self, event_type: Optional[str] = None) -> list[dict]:
        """获取日志条目，可选按类型过滤"""
        if event_type:
            return [e for e in self._entries if e.get("event") == event_type]
        return self._entries

    def get_summary(self) -> dict:
        """获取会话摘要"""
        return {
            "session_start": self._session_start,
            "session_duration": round(time.time() - self._session_start, 3),
            "total_entries": len(self._entries),
            "errors": len([e for e in self._entries if e.get("event") == "error"]),
            "warnings": len([e for e in self._entries if e.get("event") == "warning"]),
            "log_file": str(self._log_path) if self._log_path else None,
        }

    def close(self) -> None:
        """关闭日志器"""
        if self._entries:
            final = {
                "event": "session_end",
                "total_entries": len(self._entries),
                "duration": round(time.time() - self._session_start, 3),
                "ts": time.time(),
            }
            if self._log_path:
                with open(self._log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(final, ensure_ascii=False) + "\n")
