"""
ALSI — Anime Lossless Slicer & Integrator
=========================================

主入口点。支持两种启动方式:
  1. CLI 模式: python -m alsi.main run <path>
  2. 拖拽模式: 将文件/文件夹拖到 alsi.exe 或 alsi.py 上

快速开始:
    python -m alsi.main run ./my_videos/
    python -m alsi.main run ./episode_bundle.zip
    python -m alsi.main scan ./my_videos/
"""

from .cli.cli import drag_drop_entry, app


def main():
    """ALSI 主入口"""
    if not drag_drop_entry():
        app()


if __name__ == "__main__":
    main()
