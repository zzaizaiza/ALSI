# ALSI — Anime Lossless Slicer & Integrator

无损动画场景提取与合集工具。基于 FFmpeg/mkvtoolnix，支持 MKV 章节元数据识别、无损流拷贝提取与合并。

## 分支路线图

| 分支 | 名称 | 优先级 |
|------|------|--------|
| Branch-01 | Ingestion & Drop-Channel | P0 |
| Branch-02 | Core Engine & Validator | P1 |
| Branch-03 | Manual Precision & Safe-Zone UI | P2 |
| Branch-04 | Post-Process & Integration | P1 |
| Branch-05 | Intelligence & Bot Adapters | P3 |

## 环境要求

- Python >= 3.10
- FFmpeg >= 7.0, ffprobe, mkvtoolnix >= 80
- 详见 [REQUIREMENTS.md](REQUIREMENTS.md)

## 快速开始

```bash
pip install -e .
alsi <input-path>
```
