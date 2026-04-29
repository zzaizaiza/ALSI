"""
ALSI Agent — 核心编排器 (Orchestrator)

职责:
    - 生命周期管理: 初始化 → 扫描 → 解压 → 校验 → 提取 → 合并 → 后处理
    - 状态追踪: 维护任务状态机，记录每一步的执行状态
    - 配置驱动: 从 config.yaml 加载运行策略
    - 容错管理: 单步失败可控，不影响整体任务流
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class AgentState(Enum):
    """Agent 生命周期状态"""
    IDLE = "idle"
    INITIALIZING = "initializing"
    SCANNING = "scanning"
    EXTRACTING_ARCHIVES = "extracting_archives"
    FLATTENING = "flattening"
    VALIDATING = "validating"
    SLICING = "slicing"
    CONCATENATING = "concatenating"
    TAGGING = "tagging"
    CLEANING = "cleaning"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TaskContext:
    """任务上下文 — 贯穿整个任务生命周期的共享状态"""
    # 输入输出路径
    source_path: Path
    workspace_dir: Path
    output_dir: Path

    # 文件清单
    raw_files: list[Path] = field(default_factory=list)
    flattened_files: list[Path] = field(default_factory=list)

    # 任务元数据
    task_id: str = ""
    started_at: float = 0.0
    completed_at: float = 0.0
    current_state: AgentState = AgentState.IDLE

    # 配置
    config: dict = field(default_factory=dict)

    # 错误收集
    errors: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)


class ALSIAgent:
    """ALSI 核心 Agent — 协调各模块完成端到端任务"""

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self._ctx: Optional[TaskContext] = None
        self._modules: dict[str, object] = {}
        self._hooks: dict[str, list[callable]] = {
            "on_state_change": [],
            "on_file_discovered": [],
            "on_extraction_done": [],
            "on_error": [],
            "on_log": [],
        }

    # ── 生命周期 ──────────────────────────────────────────

    async def initialize(self, source_path: str | Path) -> TaskContext:
        """初始化任务上下文"""
        src = Path(source_path).resolve()
        workspace = Path(self.config.get("workspace", {}).get("temp_dir", "./temp_workspace")).resolve()
        output = Path(self.config.get("workspace", {}).get("output_dir", "./output")).resolve()

        self._ctx = TaskContext(
            source_path=src,
            workspace_dir=workspace,
            output_dir=output,
            task_id=f"alsi_{int(time.time())}",
            started_at=time.time(),
            config=self.config,
        )

        await self._transition(AgentState.INITIALIZING)
        workspace.mkdir(parents=True, exist_ok=True)
        output.mkdir(parents=True, exist_ok=True)
        return self._ctx

    async def run(self, source_path: str | Path) -> TaskContext:
        """完整运行入口：初始化 → 扫描 → 解压 → 平铺"""
        await self.initialize(source_path)

        try:
            # Branch-01: Scan
            await self._transition(AgentState.SCANNING)
            scanner = self._get_module("scanner")
            self._ctx.raw_files = await scanner.discover(self._ctx)

            # Branch-01: Extract Archives
            await self._transition(AgentState.EXTRACTING_ARCHIVES)
            extractor = self._get_module("extractor")
            self._ctx.raw_files = await extractor.process(self._ctx)

            # Branch-01: Flatten (files already in workspace from extractor)
            await self._transition(AgentState.FLATTENING)
            self._ctx.flattened_files = [
                f for f in self._ctx.raw_files if f.suffix.lower() == ".mkv"
            ]

            self._ctx.completed_at = time.time()
            await self._transition(AgentState.COMPLETED)

        except Exception as e:
            self._ctx.errors.append({
                "state": self._ctx.current_state.value,
                "error": str(e),
                "ts": time.time(),
            })
            await self._transition(AgentState.FAILED)

        return self._ctx

    async def cancel(self) -> None:
        """取消当前任务"""
        if self._ctx and self._ctx.current_state not in (
            AgentState.COMPLETED, AgentState.FAILED, AgentState.CANCELLED
        ):
            await self._transition(AgentState.CANCELLED)

    # ── 模块管理 ──────────────────────────────────────────

    def register_module(self, name: str, module: object) -> None:
        """注册子模块"""
        self._modules[name] = module

    def _get_module(self, name: str) -> object:
        if name not in self._modules:
            raise RuntimeError(f"Module '{name}' not registered. "
                               "Call agent.register_module() before run().")
        return self._modules[name]

    # ── 钩子系统 ──────────────────────────────────────────

    def on(self, event: str, callback: callable) -> None:
        """注册事件回调"""
        if event in self._hooks:
            self._hooks[event].append(callback)

    async def _emit(self, event: str, **data) -> None:
        """触发事件"""
        for cb in self._hooks.get(event, []):
            if asyncio.iscoroutinefunction(cb):
                await cb(**data)
            else:
                cb(**data)

    async def _transition(self, new_state: AgentState) -> None:
        """状态转换"""
        old_state = self._ctx.current_state if self._ctx else None
        self._ctx.current_state = new_state
        await self._emit("on_state_change", old=old_state, new=new_state, ctx=self._ctx)

    # ── 属性 ──────────────────────────────────────────────

    @property
    def context(self) -> Optional[TaskContext]:
        return self._ctx

    @property
    def state(self) -> AgentState:
        return self._ctx.current_state if self._ctx else AgentState.IDLE

    @property
    def elapsed(self) -> float:
        if not self._ctx:
            return 0.0
        end = self._ctx.completed_at or time.time()
        return end - self._ctx.started_at
