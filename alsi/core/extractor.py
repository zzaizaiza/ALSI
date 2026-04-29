"""
Archive Extractor — 智能解压与平铺模块 (Branch-01)

职责:
    - 自动识别 .zip / .7z 压缩包
    - 递归处理多层嵌套压缩包
    - 提取所有 .mkv 文件平铺至 temp_workspace
    - 自动处理文件名冲突 (重命名)
    - 非 mkv 文件静默忽略
"""

from __future__ import annotations

import asyncio
import shutil
import zipfile
from pathlib import Path
from typing import Optional

from ..agent import TaskContext, ALSIAgent


class ArchiveExtractor:
    """压缩包解压器 — 支持 zip/7z 递归解压"""

    def __init__(self, agent: ALSIAgent):
        self._agent = agent

    async def process(self, ctx: TaskContext) -> list[Path]:
        """处理所有压缩文件，返回所有 .mkv 文件列表"""
        final_files: list[Path] = []
        archive_files = [f for f in ctx.raw_files if self._is_archive(f)]
        direct_mkv = [f for f in ctx.raw_files if f.suffix.lower() == ".mkv"]

        # 直接传入的 mkv 文件
        for mkv in direct_mkv:
            dst = ctx.workspace_dir / mkv.name
            if mkv.parent != ctx.workspace_dir:
                dst = await self._copy_file(mkv, dst)
            final_files.append(dst)

        # 需要解压的压缩包
        loop = asyncio.get_event_loop()
        for archive in archive_files:
            try:
                extracted = await loop.run_in_executor(
                    None, self._extract_archive, archive, ctx.workspace_dir
                )
                final_files.extend(extracted)
            except Exception as e:
                ctx.errors.append({
                    "type": "extraction_failed",
                    "file": str(archive),
                    "error": str(e),
                })

        return final_files

    def _is_archive(self, path: Path) -> bool:
        """判断是否为压缩文件"""
        return path.suffix.lower() in {".zip", ".7z"}

    async def _copy_file(self, src: Path, dst: Path) -> Path:
        """复制文件到目标目录，返回实际写入路径"""
        loop = asyncio.get_event_loop()
        dst = self._resolve_conflict(dst)
        await loop.run_in_executor(None, shutil.copy2, src, dst)
        return dst

    def _extract_archive(self, archive_path: Path, target_dir: Path) -> list[Path]:
        """解压压缩包 (同步，在 executor 中运行)"""
        extracted: list[Path] = []
        suffix = archive_path.suffix.lower()

        if suffix == ".zip":
            extracted = self._extract_zip(archive_path, target_dir)
        elif suffix == ".7z":
            extracted = self._extract_7z(archive_path, target_dir)

        return extracted

    def _extract_zip(self, archive_path: Path, target_dir: Path) -> list[Path]:
        """解压 zip 文件，递归处理嵌套压缩包"""
        mkv_files: list[Path] = []
        with zipfile.ZipFile(archive_path, "r") as zf:
            # 第一遍: 提取所有 mkv
            for name in zf.namelist():
                if name.lower().endswith(".mkv"):
                    zf.extract(name, target_dir)
                    src = target_dir / name
                    dst = target_dir / Path(name).name
                    if src != dst:
                        dst = self._resolve_conflict(dst)
                        src.replace(dst)
                    mkv_files.append(dst)

            # 第二遍: 递归解压嵌套压缩包
            temp_dir = target_dir / "_nested_extract"
            for name in zf.namelist():
                if name.lower().endswith((".zip", ".7z")):
                    zf.extract(name, temp_dir)
                    nested = temp_dir / name
                    if nested.exists():
                        nested_mkv = self._extract_archive(nested, target_dir)
                        mkv_files.extend(nested_mkv)

        # 清理嵌套解压临时目录
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

        return mkv_files

    def _extract_7z(self, archive_path: Path, target_dir: Path) -> list[Path]:
        """解压 7z 文件 (需要 py7zr)"""
        mkv_files: list[Path] = []
        try:
            import py7zr
            with py7zr.SevenZipFile(archive_path, "r") as szf:
                # 获取所有 mkv 文件列表
                all_names = szf.getnames()
                mkv_names = [n for n in all_names if n.lower().endswith(".mkv")]

                if mkv_names:
                    szf.extract(target_dir, targets=mkv_names)
                    for name in mkv_names:
                        src = target_dir / name
                        dst = target_dir / Path(name).name
                        if src != dst:
                            dst = self._resolve_conflict(dst)
                            src.replace(dst)
                        mkv_files.append(dst)

                # 递归处理嵌套压缩包
                nested_names = [n for n in all_names
                                if n.lower().endswith((".zip", ".7z"))]
                if nested_names:
                    temp_dir = target_dir / "_nested_extract"
                    szf.extract(temp_dir, targets=nested_names)
                    for name in nested_names:
                        nested = temp_dir / name
                        if nested.exists():
                            nested_mkv = self._extract_archive(nested, target_dir)
                            mkv_files.extend(nested_mkv)

            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

        except ImportError:
            raise RuntimeError(
                "py7zr is required for 7z extraction. "
                "Install with: pip install py7zr"
            )

        return mkv_files

    def _resolve_conflict(self, path: Path) -> Path:
        """处理文件名冲突 — 'file(2).mkv' 模式"""
        if not path.exists():
            return path

        stem = path.stem
        suffix = path.suffix
        counter = 2
        while True:
            new_path = path.with_name(f"{stem}({counter}){suffix}")
            if not new_path.exists():
                return new_path
            counter += 1
