"""
ALSI CLI — 命令行入口与拖拽支持 (Branch-01)

设计:
    - 支持直接运行 CLI 参数
    - 支持拖拽文件和文件夹到可执行文件
    - Rich 进度显示
    - 实时结构化日志输出

拖拽支持说明:
    在 Windows 上, 将文件/文件夹拖到 .exe 上时,
    sys.argv 会捕获拖入的路径。CLI 自动识别并立即启动。
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path
from typing import Optional

import typer

from ..agent import ALSIAgent, AgentState
from ..core.scanner import FileScanner
from ..core.extractor import ArchiveExtractor
from ..core.workspace import WorkspaceManager
from ..utils.logger import StructuredLogger

app = typer.Typer(
    name="alsi",
    help="Anime Lossless Slicer & Integrator — 动画无损提取与合集工具",
    no_args_is_help=True,
)


def _build_agent(config_path: Optional[Path] = None) -> ALSIAgent:
    """构建配置好的 Agent 实例"""
    import yaml

    config = {}
    if config_path and config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}

    agent = ALSIAgent(config=config)

    # 注册 Branch-01 核心模块
    agent.register_module("scanner", FileScanner(agent))
    agent.register_module("extractor", ArchiveExtractor(agent))
    agent.register_module("workspace", WorkspaceManager(agent))

    # 注册结构化日志钩子
    logger = StructuredLogger(config)
    agent.on("on_state_change", logger.on_state_change)
    agent.on("on_file_discovered", logger.on_file_discovered)
    agent.on("on_error", logger.on_error)

    return agent


@app.command()
def run(
    source: str = typer.Argument(
        ..., help="输入路径 — 文件、文件夹或压缩包路径"
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", "-c", help="配置文件路径"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="详细输出模式"
    ),
):
    """运行 ALSI 完整流程 (Branch-01)"""
    agent = _build_agent(config)
    ctx = asyncio.run(agent.run(source))

    print(f"\n{'='*50}")
    print(f"  Task ID:     {ctx.task_id}")
    print(f"  State:       {ctx.current_state.value}")
    print(f"  Elapsed:     {agent.elapsed:.2f}s")
    print(f"  Files found: {len(ctx.flattened_files)}")
    print(f"  Errors:      {len(ctx.errors)}")
    print(f"{'='*50}")

    if ctx.current_state == AgentState.FAILED:
        print(f"\n!!! Task FAILED with {len(ctx.errors)} error(s) !!!")
        for err in ctx.errors:
            print(f"  - [{err.get('type', 'error')}] {err.get('error', str(err))}")
        sys.exit(1)


@app.command()
def scan(
    source: str = typer.Argument(
        ..., help="输入路径"
    ),
):
    """仅执行扫描阶段 (不提取不解压)"""
    agent = _build_agent()
    ctx = asyncio.run(agent.initialize(source))
    scanner = FileScanner(agent)
    files = asyncio.run(scanner.discover(ctx))

    print(f"\nFound {len(files)} file(s) in '{source}':")
    for f in files:
        print(f"  [{agent._get_module('scanner').classify(f)}] {f}")


@app.callback()
def main():
    """ALSI — Anime Lossless Slicer & Integrator"""


def drag_drop_entry():
    """拖拽入口 — 检测是否由拖拽触发并自动运行

    使用方法:
        在 Windows 上将文件/文件夹拖到 alsi.exe 或 alsi.py 上。

    原理:
        Windows 拖拽到 exe 时, 路径会作为 sys.argv 传入。
        此函数检测并自动以 run 模式启动。
    """
    if len(sys.argv) > 1:
        # 检查是否为拖拽触发 (路径包含驱动器字母或UNC路径)
        first_arg = sys.argv[1]
        if first_arg.startswith(("\\\\", "/")) or ":" in first_arg[:3]:
            print(f"[ALSI] 检测到拖拽: {first_arg}")
            print(f"[ALSI] 自动启动扫描...")
            asyncio.run(_run_drag_drop(Path(first_arg)))
            return True
    return False


async def _run_drag_drop(path: Path) -> None:
    """拖拽后的自动执行逻辑"""
    agent = _build_agent()
    print(f"[ALSI] >>> {path.name}")
    print(f"[ALSI] 正在初始化...")

    ctx = await agent.run(path)

    elapsed = agent.elapsed
    print(f"\n[ALSI] {'='*40}")
    print(f"[ALSI]  状态:   {ctx.current_state.value}")
    print(f"[ALSI]  耗时:   {elapsed:.2f}s")
    print(f"[ALSI]  文件:   {len(ctx.flattened_files)} .mkv")
    if ctx.errors:
        print(f"[ALSI]  错误:   {len(ctx.errors)}")
    print(f"[ALSI] {'='*40}")

    if ctx.current_state == AgentState.COMPLETED:
        print(f"[ALSI] ✓ 完成! 工作区: {ctx.workspace_dir}")
    else:
        print(f"[ALSI] ✗ 失败! 请检查日志")


if __name__ == "__main__":
    if not drag_drop_entry():
        app()
