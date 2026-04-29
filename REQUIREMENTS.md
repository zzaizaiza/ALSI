# ALSI (Anime Lossless Slicer & Integrator) — 全需求规格书

> **版本**: v1.0  
> **状态**: 已封版  
> **项目定位**: 面向高配硬件优化、极速无损、Agent 友好的动画场景自动化提取与合集平台  
> **核心原则**: 流拷贝优先 (Speed) · 极简交互 (Ease) · 数据驱动 (AI-Ready)

---

## 目录

1. [项目概述](#1-项目概述)
2. [分支路线图](#2-分支路线图)
3. [核心功能细分](#3-核心功能细分)
4. [技术标准与环境](#4-技术标准与环境)
5. [架构设计](#5-架构设计)
6. [扩展方向](#6-扩展方向)
7. [附录](#7-附录)

---

## 1. 项目概述

### 1.1 项目目标

ALSI 是一个端到端的自动化工具链，用于将包含多集内容的动画 MKV 文件，基于内置章节元数据中的 `scene` 关键词进行无损提取、过滤和合并，最终生成无冗余内容的合集文件。

### 1.2 核心原则

| 原则 | 说明 |
|:---|:---|
| **流拷贝优先 (Speed)** | 99% 的操作在 `-c copy` 模式下完成，仅在必要时对非关键帧切点进行准无损重编码 |
| **极简交互 (Ease)** | 拖拽即用，零配置启动，无冗余确认按钮 |
| **数据驱动 (AI-Ready)** | 所有操作产生结构化日志（JSON Lines），供 AI Agent 分析、溯源与记忆 |

### 1.3 关键依赖

- **FFmpeg** (latest) — 核心媒体处理引擎
- **ffprobe** — 元数据提取
- **mkvtoolnix** (mkvpropedit) — 元数据回写
- **py7zr** — 7z 压缩包解压
- **Python ≥ 3.10** — 主开发语言

---

## 2. 分支路线图

### 2.1 Branch-01: Ingestion & Drop-Channel (全渠道极简输入)

**优先级**: P0 — 必须先行完成，所有后续分支依赖此层的输入能力。

#### 2.1.1 拖拽集成

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-01-01 | 支持将文件夹拖入 `.exe` 快捷方式或 Web 窗口全域 | 拖拽后 1s 内触发路径捕获 |
| REQ-01-02 | 支持将 `.zip` 文件拖入触发 | 自动识别并转入解压流程 |
| REQ-01-03 | 支持将 `.7z` 文件拖入触发 | 自动识别并转入解压流程 |
| REQ-01-04 | 支持将单个 `.mkv` 文件拖入触发 | 直接跳过解压进入扫描流程 |

#### 2.1.2 智能解压与平铺

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-01-05 | 自动识别多层级压缩包 | 嵌套 zip/7z 自动递归解压至单层 |
| REQ-01-06 | 提取所有 `.mkv` 文件 | 非 mkv 文件静默忽略 |
| REQ-01-07 | 平铺至 `temp_workspace` 目录 | 所有 mkv 位于同一层级，无子目录 |
| REQ-01-08 | 文件重名冲突处理 | 自动重命名 (如 `ep01(2).mkv`) |

#### 2.1.3 即时触发

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-01-09 | 路径捕获后立即启动扫描 | 零延迟，无确认弹窗 |
| REQ-01-10 | 扫描进度通过结构化日志实时输出 | `session_log.jsonl` 中记录每个文件的状态 |

#### 2.1.4 工作区管理

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-01-11 | `temp_workspace` 自动创建 | 启动时在输出目录自动创建 |
| REQ-01-12 | 任务结束后清理临时文件 | 支持自动清理模式和保留模式 |

---

### 2.2 Branch-02: Core Engine & Consistency Validator (核心引擎与校验层)

**优先级**: P1 — 紧随 Branch-01 启动。

#### 2.2.1 无损手术刀

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-02-01 | 基于 `ffmpeg -c copy -map 0` 提取章节 | 保留所有原始流（多音轨、多字幕、封面） |
| REQ-02-02 | 支持 `-avoid_negative_ts make_non_negative` | 剪辑后时间戳正常 |
| REQ-02-03 | concat demuxer 无损合并片段 | 最终输出含全部片段 |

#### 2.2.2 一致性预检 (Consistency Validator)

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-02-04 | 深度扫描对比分辨率 | 列出所有不一致的文件 |
| REQ-02-05 | 对比像素格式 (8bit/10bit) | 列出所有不一致的文件 |
| REQ-02-06 | 对比采样率 | 列出所有不一致的文件 |
| REQ-02-07 | 对比编码级别 (Profile) | 列出所有不一致的文件 |
| REQ-02-08 | 冲突决策 — 自动对齐 | 以第一集参数为准，自动转码对齐 |
| REQ-02-09 | 冲突决策 — 跳过冲突 | 记录冲突文件至日志，从任务中排除 |
| REQ-02-10 | 生成冲突报告 | 机器可读的结构化报告 |

#### 2.2.3 元数据提取

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-02-11 | 自动识别内置 Chapters | 使用 ffprobe 解析章节信息 |
| REQ-02-12 | 章节标题 scene 关键词过滤 | 仅提取标题含 "scene" (不区分大小写) 的章节 |
| REQ-02-13 | 空标题处理 | 跳过空标题章节，不崩溃 |
| REQ-02-14 | 文件顺序处理 | 按文件名字母/数字顺序处理 |

---

### 2.3 Branch-03: Manual Precision & Safe-Zone UI (高精手动模式)

**优先级**: P2 — 在自动化流程稳定后迭代。

#### 2.3.1 安全区预览 (Safe-Zone Preview)

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-03-01 | 硬件解码并行预提取关键帧 | 利用 4070Ti Super / M3 硬件解码器 |
| REQ-03-02 | 关键帧缓存至 RAM | 在 16GB+ 内存中维护 720p Proxy 缓存环 |
| REQ-03-03 | 双柄 Range Slider 滑动条 | 0 延迟拖拽预览 |
| REQ-03-04 | 鼠标悬停时间轴缩略图 | 毫秒级跳转 |

#### 2.3.2 智能切点 (Smart Cut)

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-03-05 | 手动选点自动吸附 I-Frame | 切点对齐最近的关键帧 |
| REQ-03-06 | 准无损重编码 | 仅对非关键帧切点的 GOP 重编码 |
| REQ-03-07 | 99% 的内容为无损 Copy | 除非必要，不触发热编码 |

---

### 2.4 Branch-04: Post-Process & Integration (后处理与集成)

**优先级**: P1 — 与 Branch-02 并行或紧随其后。

#### 2.4.1 自动化元数据回写

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-04-01 | 重新生成合集章节表 | 格式：Episode X - Title |
| REQ-04-02 | 标签继承 | 回写流语言标签 (JPN/CHI) |
| REQ-04-03 | 封面回写 | 保留原始封面或回写自定义封面 |
| REQ-04-04 | 使用 mkvpropedit 或 ffmpeg 实现 | 优先使用 mkvpropedit |

#### 2.4.2 结构化日志

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-04-05 | 输出 `session_log.jsonl` | JSON Lines 格式，每行一个事件 |
| REQ-04-06 | 记录物理文件路径 | 完整路径 + 文件哈希 |
| REQ-04-07 | 记录 PTS 时间戳映射 | 源 → 目标的时间映射关系 |
| REQ-04-08 | 记录关键帧位置 | 每个关键帧的时间偏移 |
| REQ-04-09 | 记录错误追踪堆栈 | 异常时记录完整 traceback |
| REQ-04-10 | 用于 Bot 实时播报 | 日志流可被外部订阅 |

#### 2.4.3 API-First 架构

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-04-11 | 核心逻辑 API 化 | RESTful API 接口 |
| REQ-04-12 | 支持 Headless 模式 | 无需 GUI 即可运行完整流程 |
| REQ-04-13 | Webhook 回调机制 | 任务完成/失败时推送通知 |

---

### 2.5 Branch-05: Intelligence & Bot Adapters (AI 与机器人服务)

**优先级**: P3 — 未来扩展。

#### 2.5.1 插件适配器

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-05-01 | Discord Bot 接口 | 远程指令触发 + 进度推送 |
| REQ-05-02 | Lark Bot 接口 | 远程指令触发 + 进度推送 |

#### 2.5.2 LLM 辅助剪辑

| ID | 需求 | 验收标准 |
|:---|:---|:---|
| REQ-05-03 | 支持 AI 通过语义理解下达剪辑指令 | 自然语言 → 剪辑操作 |
| REQ-05-04 | 章节名分析 | 自动理解章节语义进行筛选 |
| REQ-05-05 | OCR 辅助 | 支持 OCR 场景文本分析 |

---

## 3. 核心功能细分

### 3.1 媒体一致性校验 (Validator)

```
校验项:      分辨率 · 帧率 · 编码格式 · 像素深度 · 音轨通道数
失败处理:    冲突报告 → config.yaml 预设策略
预设策略:    strict (报错停止) | auto-align (以首集为准强制对齐) | skip (跳过冲突文件)
```

### 3.2 结构化日志 (Logging)

```jsonl
{"event": "file_scanned", "path": "/input/ep01.mkv", "resolution": "1920x1080", "fps": 23.976, "status": "ok", "ts": "2026-04-29T10:00:00Z"}
{"event": "extraction_start", "chapter": 3, "title": "scene_01", "input": "ep01.mkv", "output": "temp_workspace/ep01_scene_01.mkv", "ts": "2026-04-29T10:00:05Z"}
{"event": "consistency_conflict", "file": "ep03.mkv", "field": "pixel_format", "expected": "yuv420p10le", "actual": "yuv420p8", "action": "skip", "ts": "2026-04-29T10:00:12Z"}
```

### 3.3 GPU 预览优化 (Safe-Zone)

| 技术项 | 说明 |
|:---|:---|
| NVIDIA 解码 | `nvdec` — CUVID 硬件加速 |
| Apple 解码 | `VideoToolbox` — M 系列芯片优化 |
| Proxy 缓存环 | 720p 分辨率，16GB+ RAM 循环缓存 |

### 3.4 元数据回写 (Tagging)

| 回写项 | 来源 | 工具 |
|:---|:---|:---|
| Global Title | 用户配置或首集文件名 | mkvpropedit |
| Episode Chapters | 提取章节映射 | mkvpropedit |
| Cover Art | 首集封面或用户指定 | mkvpropedit |
| Stream Language Tags | 从源文件继承 | ffmpeg metadata |

---

## 4. 技术标准与环境

### 4.1 环境要求

| 维度 | 要求 |
|:---|:---|
| **操作系统** | Windows 10+ / macOS 14+ |
| **基础依赖** | FFmpeg (≥ 7.0), ffprobe, mkvtoolnix (≥ 80), Python ≥ 3.10 |
| **Python 依赖** | py7zr, rich, pydantic, typer, aiofiles |
| **GPU 加速** | NVIDIA 4070Ti Super+ (NVENC/NVDEC) 或 Apple M3+ (VideoToolbox) |
| **内存** | ≥ 16GB (推荐 32GB 用于 Proxy 缓存) |
| **存储** | ≥ 50GB 可用空间 (temp_workspace) |

### 4.2 性能基准

| 场景 | 目标 |
|:---|:---|
| 24min 视频预览加载 | < 1s (4070Ti Super / M3 环境) |
| 单文件章节提取 | < 5s (24min 源文件, 3 个 scene 章节) |
| 全任务周期 (10 集) | < 5min |
| 解压 1GB 压缩包 | < 30s |

### 4.3 容错标准

| 场景 | 行为 |
|:---|:---|
| 单个 mkv 损坏 | 跳过该文件，记录错误，继续处理其他文件 |
| 章节不在关键帧 | 输出警告，建议重编码，继续处理 |
| 解压失败 (密码/损坏) | 记录错误，尝试下一个文件 |
| 磁盘空间不足 | 检查可用空间，提前中止并清理 |
| ffmpeg 进程异常退出 | 捕获退出码，重试 1 次，失败则跳过 |

---

## 5. 架构设计

### 5.1 整体架构

```
┌─────────────────────────────────────────────────────────┐
│                     User Input Layer                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │ Drag-Drop│  │ CLI Args │  │ Web GUI │  │ Bot API  │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  │
└───────┼──────────────┼──────────────┼──────────────┼──────┘
        └──────────────┼──────────────┼──────────────┘
                       ▼              ▼
┌─────────────────────────────────────────────────────────┐
│                    Core Engine Layer                      │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │ Scanner  │→│  Extractor   │→│   Concatenator   │   │
│  └──────────┘  └──────┬───────┘  └──────────────────┘   │
│                       │                                  │
│  ┌──────────────────────────────────────────────────┐   │
│  │          Consistency Validator                   │   │
│  │  Resolution · FPS · PixelFormat · Profile · Audio│   │
│  └──────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────┐
│                   Post-Process Layer                      │
│  ┌──────────────────┐  ┌──────────────────┐             │
│  │ Metadata Tagger  │→│ Structured Log   │             │
│  └──────────────────┘  └──────────────────┘             │
│  ┌──────────────────┐  ┌──────────────────┐             │
│  │  Temp Cleaner    │  │  Webhook Pusher  │             │
│  └──────────────────┘  └──────────────────┘             │
└─────────────────────────────────────────────────────────┘
```

### 5.2 模块职责

| 模块 | 职责 | 所属分支 |
|:---|:---|:---|
| `scanner` | 文件发现、解压、平铺、排序 | Branch-01 |
| `workspace` | temp_workspace 生命周期管理 | Branch-01 |
| `validator` | 一致性预检、冲突报告 | Branch-02 |
| `extractor` | ffmpeg 章节提取、I-Frame 吸附 | Branch-02/03 |
| `concatenator` | concat demuxer 无损合并 | Branch-02 |
| `tagger` | 元数据回写、章节表生成 | Branch-04 |
| `logger` | 结构化日志输出 (JSON Lines) | Branch-04 |
| `api` | RESTful API + Headless 模式 | Branch-04 |
| `bot` | Discord/Lark Bot 适配器 | Branch-05 |
| `llm` | LLM 语义接口 | Branch-05 |

### 5.3 数据流 (Branch-01)

```
用户拖拽 ──→ 路径捕获
              │
              ▼
        文件类型判断
         ├── .zip/.7z ──→ 智能解压 ──→ 递归平铺 ──→ temp_workspace
         ├── 文件夹   ──→ 递归扫描 ──→ 平铺 mkv  ──→ temp_workspace
         └── .mkv    ──→ 直接复制   ──→ temp_workspace
                            │
                            ▼
                      扫描完成通知
                            │
                            ▼
                      session_log.jsonl 记录
                            │
                            ▼
                      [待 Branch-02 处理]
```

---

## 6. 扩展方向

1. **Discord/Lark Bot**: 支持上传链接，服务器处理后返回下载链接
2. **LLM Agent**: 接入 Claude 3 / GPT-4，自然语言剪辑指令
3. **云存储集成**: 直连阿里云盘 / Google Drive 自动归档
4. **Web UI**: 基于 FastAPI + React 的管理界面
5. **批量任务队列**: 支持后台排队处理多任务

---

## 7. 附录

### 7.1 术语表

| 术语 | 说明 |
|:---|:---|
| I-Frame | 关键帧，可独立解码的视频帧 |
| GOP | Group of Pictures，图像组 |
| Proxy | 低分辨率代理媒体用于预览 |
| Concat Demuxer | FFmpeg 的 concat 分离器模式 |
| Stream Copy | 流拷贝，不重新编码直接复制 |

### 7.2 配置参考 (config.yaml)

```yaml
# ALSI 配置文件
project:
  name: "Anime Lossless Slicer & Integrator"
  version: "1.0.0"

workspace:
  temp_dir: "./temp_workspace"
  output_dir: "./output"
  cleanup: true  # 任务结束后清理临时文件

validator:
  strategy: "auto-align"  # strict | auto-align | skip
  checks:
    - resolution
    - fps
    - pixel_format
    - codec
    - audio_channels

extractor:
  chapter_keyword: "scene"
  case_sensitive: false
  i_frame_align: true
  retry_count: 1

logging:
  format: "jsonl"
  output: "./session_log.jsonl"
  level: "INFO"

ffmpeg:
  path: "ffmpeg"       # 自定义路径
  ffprobe_path: "ffprobe"
  extra_args: []
```

### 7.3 修订历史

| 版本 | 日期 | 修订人 | 说明 |
|:---|:---|:---|:---|
| v1.0 | 2026-04-29 | — | 初始封版 |
