"""
HarnessAgent — ALSI 开发测试框架

设计目标:
    - 提供标准化的测试环境
    - 支持 Branch-01 各模块的独立验证
    - 自动生成测试数据集
    - 收集测试报告 (供 Agent 分析)
    - 场景回放与回归测试
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional


# ── 测试结果模型 ──────────────────────────────────────────


@dataclass
class TestResult:
    """单个测试结果"""
    name: str
    status: str  # passed | failed | skipped | error
    duration: float
    error: Optional[str] = None
    details: dict = field(default_factory=dict)


@dataclass
class TestSuiteResult:
    """测试套件结果"""
    suite_name: str
    results: list[TestResult] = field(default_factory=list)
    started_at: float = 0.0
    completed_at: float = 0.0

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.status == "passed")

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if r.status == "failed")

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def duration(self) -> float:
        return self.completed_at - self.started_at if self.completed_at > 0 else 0.0

    def to_dict(self) -> dict:
        return {
            "suite": self.suite_name,
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "duration_s": round(self.duration, 3),
            "results": [
                {
                    "name": r.name,
                    "status": r.status,
                    "duration_s": round(r.duration, 3),
                    "error": r.error,
                    "details": r.details,
                }
                for r in self.results
            ],
            "ts": datetime.now().isoformat(),
        }


# ── Mock 数据生成器 ────────────────────────────────────────


class MockDataGenerator:
    """生成测试用模拟数据

    由于真实 MKV 文件较大, 我们生成:
      - 空的 .mkv 文件 (占位)
      - 包含 .mkv 的 .zip 压缩包
      - 多层嵌套压缩包
      - 文件名冲突场景
      - 非 mkv 文件 (噪声)
    """

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.created_files: list[Path] = []

    def create_empty_mkv(self, name: str, size_bytes: int = 1024) -> Path:
        """创建模拟 MKV 文件 (实际为二进制填充)"""
        path = self.base_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            f.write(os.urandom(size_bytes))
        self.created_files.append(path)
        return path

    def create_zip_with_mkvs(
        self, archive_name: str, mkv_names: list[str], nested: Optional[list[str]] = None
    ) -> Path:
        """创建包含 MKV 的 ZIP 压缩包"""
        zip_path = self.base_dir / archive_name
        zip_path.parent.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for mkv_name in mkv_names:
                info = zipfile.ZipInfo(mkv_name)
                # 写入少量模拟数据
                zf.writestr(info, os.urandom(512))
            if nested:
                for nested_name in nested:
                    info = zipfile.ZipInfo(nested_name)
                    zf.writestr(info, os.urandom(256))

        self.created_files.append(zip_path)
        return zip_path

    def create_directory_structure(self) -> Path:
        """创建复杂目录结构用于测试扫描"""
        root = self.base_dir / "test_struct"
        root.mkdir(parents=True, exist_ok=True)

        # 正常文件
        for i in range(1, 13):
            self.create_empty_mkv(root / f"ep{i:02d}.mkv")

        # 子目录
        sub = root / "extras"
        sub.mkdir(exist_ok=True)
        self.create_empty_mkv(sub / "ova_01.mkv")
        self.create_empty_mkv(sub / "ova_02.mkv")

        # 噪声文件
        (root / "cover.jpg").write_text("fake jpg")
        (root / "subs.srt").write_text("fake subtitle")
        (root / "notes.txt").write_text("some notes")

        return root

    def create_conflict_scenario(self) -> tuple[Path, Path]:
        """创建文件名冲突场景"""
        dup_a = self.base_dir / "conflict_a"
        dup_b = self.base_dir / "conflict_b"
        dup_a.mkdir(parents=True, exist_ok=True)
        dup_b.mkdir(parents=True, exist_ok=True)
        a = self.create_empty_mkv(dup_a / "ep01.mkv")
        b = self.create_empty_mkv(dup_b / "ep01.mkv")
        return a, b

    def create_nested_archive_scenario(self) -> Path:
        """创建多层嵌套压缩包

        结构: outer.zip
                ├── inner.zip
                │    └── ep03.mkv
                ├── ep01.mkv
                └── ep02.mkv
        """
        inner_zip = self.base_dir / "inner.zip"
        with zipfile.ZipFile(inner_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(zipfile.ZipInfo("ep03.mkv"), os.urandom(512))

        outer_zip = self.base_dir / "outer.zip"
        with zipfile.ZipFile(outer_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(zipfile.ZipInfo("ep01.mkv"), os.urandom(512))
            zf.writestr(zipfile.ZipInfo("ep02.mkv"), os.urandom(512))
            # 嵌套压缩包
            zf.write(inner_zip, "inner.zip")

        self.created_files.append(inner_zip)
        self.created_files.append(outer_zip)
        outer_zip_path = self.base_dir / "outer.zip"
        # Clean up inner zip since it's now inside outer
        inner_zip.unlink(missing_ok=True)
        self.created_files = [f for f in self.created_files if f != inner_zip]
        return outer_zip_path

    def cleanup(self):
        """清理所有生成的测试数据"""
        for f in self.created_files:
            if f.exists():
                f.unlink()
        self.created_files.clear()


# ── 测试场景定义 ──────────────────────────────────────────


class TestScenario:
    """单个测试场景"""

    def __init__(self, name: str, fn: Callable, description: str = ""):
        self.name = name
        self.fn = fn
        self.description = description

    async def run(self, harness: "HarnessAgent") -> TestResult:
        start = time.time()
        try:
            if asyncio.iscoroutinefunction(self.fn):
                await self.fn(harness)
            else:
                self.fn(harness)
            return TestResult(
                name=self.name,
                status="passed",
                duration=time.time() - start,
            )
        except Exception as e:
            return TestResult(
                name=self.name,
                status="failed",
                duration=time.time() - start,
                error=f"{type(e).__name__}: {e}",
            )


# ── 核心 HarnessAgent ─────────────────────────────────────


class HarnessAgent:
    """开发测试框架主控器

    用法:
        harness = HarnessAgent(workspace=Path("./harness/test_data"))
        harness.add_scenario(TestScenario("test_scan", my_test_fn))
        results = await harness.run_all()
        harness.report(results)
    """

    def __init__(self, workspace: Optional[Path] = None):
        self._workspace = workspace or Path(tempfile.mkdtemp(prefix="alsi_harness_"))
        self._workspace.mkdir(parents=True, exist_ok=True)
        self._mock = MockDataGenerator(self._workspace / "mock")
        self._scenarios: list[TestScenario] = []
        self._report_path: Optional[Path] = None

    # ── 场景管理 ──────────────────────────────────────────

    def add_scenario(self, scenario: TestScenario) -> None:
        """注册测试场景"""
        self._scenarios.append(scenario)

    def add_scenarios(self, scenarios: list[TestScenario]) -> None:
        """批量注册测试场景"""
        self._scenarios.extend(scenarios)

    # ── 执行 ──────────────────────────────────────────────

    async def run_all(self, suite_name: str = "ALSI Branch-01") -> TestSuiteResult:
        """运行所有已注册的测试场景"""
        suite = TestSuiteResult(suite_name=suite_name, started_at=time.time())

        print(f"\n{'='*60}")
        print(f"  HarnessAgent: {suite_name}")
        print(f"  Workspace:    {self._workspace}")
        print(f"  Scenarios:    {len(self._scenarios)}")
        print(f"{'='*60}\n")

        for scenario in self._scenarios:
            print(f"  ▶ {scenario.name}... ", end="", flush=True)
            result = await scenario.run(self)
            suite.results.append(result)

            if result.status == "passed":
                print(f"✓ ({result.duration:.3f}s)")
            else:
                print(f"✗ ({result.duration:.3f}s)")
                if result.error:
                    print(f"    └─ {result.error}")

        suite.completed_at = time.time()

        # 输出摘要
        print(f"\n{'─'*60}")
        print(f"  结果: {suite.passed}/{suite.total} 通过"
              f" ({suite.duration:.2f}s)")
        if suite.failed:
            for r in suite.results:
                if r.status == "failed":
                    print(f"  ✗ {r.name}: {r.error}")
        print(f"{'─'*60}\n")

        return suite

    async def run_single(self, name: str) -> Optional[TestResult]:
        """运行单个测试场景"""
        for scenario in self._scenarios:
            if scenario.name == name:
                return await scenario.run(self)
        print(f"  ✗ 未找到场景: {name}")
        return None

    # ── 报告 ──────────────────────────────────────────────

    def report(self, suite: TestSuiteResult, path: Optional[Path] = None) -> Path:
        """生成测试报告"""
        report_path = path or (self._workspace / f"report_{suite.suite_name.lower().replace(' ', '_')}.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)

        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(suite.to_dict(), f, indent=2, ensure_ascii=False)

        print(f"  📋 报告已保存: {report_path}")
        self._report_path = report_path
        return report_path

    # ── 属性 ──────────────────────────────────────────────

    @property
    def workspace(self) -> Path:
        return self._workspace

    @property
    def mock(self) -> MockDataGenerator:
        return self._mock

    def cleanup(self):
        """清理测试工作区"""
        if self._workspace.exists() and self._workspace.name.startswith("alsi_harness_"):
            shutil.rmtree(self._workspace, ignore_errors=True)


# ── 内置测试场景 (Branch-01) ─────────────────────────────


async def scenario_scan_directory(harness: HarnessAgent):
    """测试场景: 扫描目录并发现 MKV 文件"""
    from alsi.agent import ALSIAgent
    from alsi.core.scanner import FileScanner

    test_dir = harness.mock.create_directory_structure()
    agent = ALSIAgent()
    agent.register_module("scanner", FileScanner(agent))
    ctx = await agent.initialize(test_dir)

    scanner = FileScanner(agent)
    files = await scanner.discover(ctx)

    mkv_files = [f for f in files if f.suffix.lower() == ".mkv"]
    assert len(mkv_files) == 14, f"预期 14 个 MKV, 实际 {len(mkv_files)}"
    assert test_dir / "cover.jpg" not in files, "不应包含非 MKV 文件"


async def scenario_scan_single_mkv(harness: HarnessAgent):
    """测试场景: 扫描单个 MKV 文件"""
    from alsi.agent import ALSIAgent
    from alsi.core.scanner import FileScanner

    mkv = harness.mock.create_empty_mkv("ep01.mkv")
    agent = ALSIAgent()
    agent.register_module("scanner", FileScanner(agent))
    ctx = await agent.initialize(mkv)

    scanner = FileScanner(agent)
    files = await scanner.discover(ctx)

    assert len(files) == 1, f"预期 1 个文件, 实际 {len(files)}"
    assert files[0].name == "ep01.mkv"


async def scenario_extract_zip_archive(harness: HarnessAgent):
    """测试场景: 解压包含 MKV 的 ZIP 压缩包"""
    from alsi.agent import ALSIAgent
    from alsi.core.extractor import ArchiveExtractor
    from alsi.core.scanner import FileScanner

    agent = ALSIAgent(config={"workspace": {"temp_dir": str(harness.workspace / "temp")}})
    agent.register_module("scanner", FileScanner(agent))
    agent.register_module("extractor", ArchiveExtractor(agent))

    zip_path = harness.mock.create_zip_with_mkvs(
        "test_bundle.zip",
        ["ep01.mkv", "ep02.mkv", "ep03.mkv"],
    )
    ctx = await agent.initialize(zip_path)

    scanner = FileScanner(agent)
    ctx.raw_files = await scanner.discover(ctx)

    extractor = ArchiveExtractor(agent)
    files = await extractor.process(ctx)

    assert len(files) == 3, f"预期 3 个 MKV, 实际 {len(files)}"
    for f in files:
        assert f.suffix.lower() == ".mkv", f"文件不是 MKV: {f}"


async def scenario_extract_nested_zip(harness: HarnessAgent):
    """测试场景: 解压多层嵌套压缩包"""
    from alsi.agent import ALSIAgent
    from alsi.core.extractor import ArchiveExtractor
    from alsi.core.scanner import FileScanner

    agent = ALSIAgent(config={"workspace": {"temp_dir": str(harness.workspace / "nested_temp")}})
    agent.register_module("scanner", FileScanner(agent))
    agent.register_module("extractor", ArchiveExtractor(agent))

    outer_zip = harness.mock.create_nested_archive_scenario()
    ctx = await agent.initialize(outer_zip)

    scanner = FileScanner(agent)
    ctx.raw_files = await scanner.discover(ctx)

    extractor = ArchiveExtractor(agent)
    files = await extractor.process(ctx)

    assert len(files) == 3, f"预期 3 个 MKV (含嵌套), 实际 {len(files)}"


async def scenario_file_conflict_resolution(harness: HarnessAgent):
    """测试场景: 文件名冲突自动重命名"""
    from alsi.agent import ALSIAgent
    from alsi.core.extractor import ArchiveExtractor

    agent = ALSIAgent(config={"workspace": {"temp_dir": str(harness.workspace / "conflict_temp")}})
    agent.register_module("extractor", ArchiveExtractor(agent))

    # 创建冲突场景: 两个文件同名但来自不同源
    a, b = harness.mock.create_conflict_scenario()
    ctx = await agent.initialize(a)
    ctx.raw_files = [a, b]

    extractor = ArchiveExtractor(agent)
    files = await extractor.process(ctx)

    # 应有 ep01.mkv 和 ep01(2).mkv
    names = [f.name for f in files]
    assert "ep01.mkv" in names
    has_renamed = any("ep01(2)" in name for name in names)
    assert has_renamed, f"应包含重命名文件, 实际: {names}"


async def scenario_natural_sort(harness: HarnessAgent):
    """测试场景: 自然排序"""
    from alsi.agent import ALSIAgent
    from alsi.core.scanner import FileScanner, natural_sort_key

    # 自然排序: ep2 应在 ep10 之前
    names = ["ep10.mkv", "ep2.mkv", "ep1.mkv"]
    sorted_names = sorted(names, key=lambda n: natural_sort_key(Path(n)))
    assert sorted_names == ["ep1.mkv", "ep2.mkv", "ep10.mkv"], \
        f"自然排序失败: {sorted_names}"


async def scenario_structured_logging(harness: HarnessAgent):
    """测试场景: 结构化日志输出"""
    from alsi.utils.logger import StructuredLogger

    log_path = harness.workspace / "test_session.jsonl"
    logger = StructuredLogger({"logging": {"output": str(log_path)}})

    logger.info("测试消息", module="harness")
    logger.warning("测试警告", module="harness")
    logger.error("测试错误")

    entries = logger.get_entries()
    assert len(entries) == 3, f"预期 3 条日志, 实际 {len(entries)}"

    # 验证文件写入
    assert log_path.exists()
    lines = log_path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 3

    # 验证 JSON 格式
    for line in lines:
        data = json.loads(line)
        assert "event" in data
        assert "ts" in data


async def scenario_agent_lifecycle(harness: HarnessAgent):
    """测试场景: Agent 完整生命周期 (Branch-01)"""
    from alsi.agent import ALSIAgent, AgentState
    from alsi.core.scanner import FileScanner
    from alsi.core.extractor import ArchiveExtractor
    from alsi.core.workspace import WorkspaceManager

    # 准备测试数据
    zip_path = harness.mock.create_zip_with_mkvs(
        "lifecycle_test.zip",
        ["ep01.mkv", "ep02.mkv", "ep03.mkv"],
    )

    agent = ALSIAgent(config={
        "workspace": {
            "temp_dir": str(harness.workspace / "lifecycle_temp"),
            "output_dir": str(harness.workspace / "lifecycle_output"),
            "cleanup": False,
        }
    })
    agent.register_module("scanner", FileScanner(agent))
    agent.register_module("extractor", ArchiveExtractor(agent))
    agent.register_module("workspace", WorkspaceManager(agent))

    ctx = await agent.run(zip_path)

    assert ctx.current_state == AgentState.COMPLETED, \
        f"预期 COMPLETED, 实际 {ctx.current_state.value}"
    assert len(ctx.flattened_files) == 3, \
        f"预期 3 个文件, 实际 {len(ctx.flattened_files)}"
    assert agent.elapsed > 0


# ── 内置场景注册 ──────────────────────────────────────────


def register_branch01_scenarios(harness: HarnessAgent) -> HarnessAgent:
    """注册 Branch-01 的所有内置测试场景"""
    scenarios = [
        TestScenario(
            "scan_directory",
            scenario_scan_directory,
            "扫描目录应发现所有 MKV 文件，忽略非 MKV 文件",
        ),
        TestScenario(
            "scan_single_mkv",
            scenario_scan_single_mkv,
            "扫描单个 MKV 文件应正确返回",
        ),
        TestScenario(
            "extract_zip_archive",
            scenario_extract_zip_archive,
            "解压 ZIP 应提取所有 MKV 文件",
        ),
        TestScenario(
            "extract_nested_zip",
            scenario_extract_nested_zip,
            "应能递归解压多层嵌套压缩包",
        ),
        TestScenario(
            "file_conflict_resolution",
            scenario_file_conflict_resolution,
            "文件名冲突时自动重命名",
        ),
        TestScenario(
            "natural_sort",
            scenario_natural_sort,
            "自然排序应在扫描时正确处理",
        ),
        TestScenario(
            "structured_logging",
            scenario_structured_logging,
            "结构化日志应正确写入 JSON Lines",
        ),
        TestScenario(
            "agent_lifecycle",
            scenario_agent_lifecycle,
            "Agent 完整生命周期 (Branch-01) 应成功完成",
        ),
    ]
    harness.add_scenarios(scenarios)
    return harness


# ── CLI 入口 ──────────────────────────────────────────────


async def run_harness_cli():
    """HarnessAgent CLI 入口"""
    import argparse

    parser = argparse.ArgumentParser(description="ALSI HarnessAgent — 开发测试框架")
    parser.add_argument("--workspace", "-w", type=str, default=None,
                        help="测试工作区路径 (默认: 临时目录)")
    parser.add_argument("--report", "-r", type=str, default=None,
                        help="测试报告输出路径")
    parser.add_argument("--scenario", "-s", type=str, default=None,
                        help="仅运行指定场景名称")
    parser.add_argument("--keep", action="store_true",
                        help="保留测试工作区 (不清理)")

    args = parser.parse_args()

    workspace = Path(args.workspace) if args.workspace else None
    harness = HarnessAgent(workspace=workspace)
    register_branch01_scenarios(harness)

    try:
        if args.scenario:
            result = await harness.run_single(args.scenario)
            if result:
                print(f"\n  结果: {result.status} ({result.duration:.3f}s)")
        else:
            suite = await harness.run_all()
            report_path = Path(args.report) if args.report else None
            harness.report(suite, report_path)
    finally:
        if not args.keep:
            harness.cleanup()


if __name__ == "__main__":
    asyncio.run(run_harness_cli())
