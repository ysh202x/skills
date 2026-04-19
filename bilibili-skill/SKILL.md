---
name: video-summarizer
description: Downloads and summarizes YouTube and Bilibili video content using scripts in this skill—subtitles, Whisper transcription, structured summaries, method extraction, and Q&A. Use when the user pastes a video URL, asks to 总结/归纳/转录 a 视频, or asks questions about video content (Chinese or English).
---

# 视频下载与总结（Cursor）

## 在 Cursor 中的用法

- **Skill 根目录**：与本文件 `SKILL.md` 同级的文件夹（仓库内一般为 `.cursor/skills/bilibili-skill/`）。下文记为 **`{skillRoot}`** — 执行命令时请替换为**绝对路径**或从该目录作为工作目录运行。
- **终端**：在 Cursor 集成终端中运行下列 `python` 命令（Windows / macOS / Linux 均可，已安装 Python 3）。
- **读取文件**：用编辑器或让助手使用 Read 工具读取生成的 `transcript.txt` 等产物后再做分析。
- 本 skill **不依赖** Claude Code 的 `allowed-tools` 等字段；仅需当前环境的 Python、脚本与可选依赖。

## 功能概述

1. **视频下载**：支持 YouTube 与 B站（bilibili.com / b23.tv）
2. **字幕提取**：优先官方字幕或 CC
3. **语音转文字**：无字幕时用 Whisper（API 或本地）
4. **内容分析**：总结、方法归纳、基于转录的问答

## 支持的平台

- YouTube（youtube.com、youtu.be）
- 哔哩哔哩（bilibili.com、b23.tv）

## 工作流程

### 步骤 1：依赖检查

```bash
python "{skillRoot}/scripts/setup_check.py"
```

若缺少依赖，按脚本提示安装。常见方式：

- **yt-dlp、ffmpeg**：macOS 可用 `brew install yt-dlp ffmpeg`；Windows 可用 `winget install yt-dlp` / `winget install ffmpeg`，或自行下载并加入 `PATH`。
- **Python 包**：`pip install openai`（仅用 Whisper API 时需要）；本地 Whisper 见 `transcribe.py` 说明。

### 步骤 2：下载视频 / 提取字幕

```bash
python "{skillRoot}/scripts/download.py" --url "VIDEO_URL" --output "{skillRoot}/output"
```

B 站若需登录态字幕，可尝试从浏览器导出 Cookie（示例为 Chrome）：

```bash
python "{skillRoot}/scripts/download.py" --url "VIDEO_URL" --output "{skillRoot}/output" --cookies-from-browser chrome
```

### 步骤 3：提取字幕文本

```bash
python "{skillRoot}/scripts/extract_subtitles.py" --input-dir "{skillRoot}/output" --output "{skillRoot}/output/transcript.txt"
```

### 步骤 4：语音转文字（无字幕时）

在 `{skillRoot}/` 下可复制 `config.json.example` 为 **`config.json`**，用字段控制转写方式：

- **`whisper_mode`**：`api` = OpenAI Whisper API；`local` = 本机转录；`disabled` = 禁止（可用命令行覆盖）
- **`whisper_backend`**（仅 local）：`faster` = **faster-whisper**（已 `pip install faster-whisper` 时推荐）；`openai` = **openai-whisper**。不写则已安装 faster-whisper 时自动用 `faster`
- **`openai_api_key`**：API 模式密钥（也可用环境变量 `OPENAI_API_KEY`）
- **`whisper_model`**：faster-whisper 常用 `base` / `small` / `medium`；openai-whisper 可用 `turbo` 等
- **`language`**：如 `zh`、`en`

命令行 **`--local` / `--api`** 覆盖 `whisper_mode`；**`--backend faster|openai`** 覆盖本机引擎。

带时间戳（示例，模式由配置决定）：

```bash
python "{skillRoot}/scripts/transcribe.py" --input-dir "{skillRoot}/output" --output "{skillRoot}/output/transcript.txt" --timestamps
```

**注意**：总结若需对应视频时间点，尽量使用 `--timestamps`。

### 步骤 5：内容分析

读取 `{skillRoot}/output/transcript.txt`，按用户需求完成总结、归纳或问答。

## 分析类型

### 1. 视频总结

- 主题与核心观点  
- 分段概述  
- 关键信息与数据  
- 结论与要点  

### 2. 方法归纳

- 提取可操作步骤  
- 标注前提与注意事项  

### 3. 问答模式

- 依据转录定位片段  
- 如实回答；可引用原话  

## 自动保存总结（可选）

若用户希望落盘，可将 Markdown 保存到**工作区**内便于版本管理，例如：

- `{workspaceRoot}/video-summaries/`

命名建议：`YYYY-MM-DD-视频标题简述.md`（与用户确认路径后再写入）。

### Markdown 总结模板

```markdown
# 视频标题

> **视频来源**: [平台] - [频道名]
> **总结时间**: YYYY-MM-DD

---

## 核心观点
[一句话概括视频核心]

---

## 主要内容

### 一、[主题1] [时间戳范围]
- 要点1
- 要点2

### 二、[主题2] [时间戳范围]
- 要点1
- 要点2

---

## 关键要点/方法清单
- [ ] 要点1
- [ ] 要点2

---

*总结由 Cursor 根据本 skill 工作流生成*
```

## 输出文件说明

下载完成后，`{skillRoot}/output/` 下常见：

- `*.info.json` — 元信息  
- `*.srt` / `*.vtt` — 字幕（如有）  
- `*.m4a` / `*.mp3` — 音频（用于转录）  
- `transcript.txt` — 合并后的转录文本  

## 错误处理

- 无法下载：检查 URL、网络与平台限制  
- B 站需 Cookie：按步骤 2 配置浏览器 Cookie  
- Whisper API 失败：改用 `--local` 或检查密钥  
- 音频过大：依赖 `transcribe.py` 的分段逻辑  

## 清理

```bash
# Windows PowerShell 示例
Remove-Item -Recurse -Force "{skillRoot}/output/*"

# macOS / Linux
# rm -rf "{skillRoot}/output/*"
```

## 示例用法

- 「总结这个视频 https://www.youtube.com/watch?v=xxxxx」
- 「归纳这个 B 站教程里的步骤 https://www.bilibili.com/video/BVxxxxx」
- 「这个视频讲了什么？[URL]」
- 「视频里提到了哪些步骤？[URL]」

## 附加说明

- 若仓库内另有 **`video_subtitle.py`**（同 skill 目录下），可与本 `scripts/` 流水线二选一使用；以用户当前目录与文档为准。  
- 更细的提示词或平台说明见 `references/` 下文件。
