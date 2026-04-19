# Video Summarizer — Cursor Skill

用于 [Cursor](https://cursor.com) 的视频总结 Skill：下载 YouTube / B 站内容，提取字幕或语音转文字，并生成结构化总结。Agent 通过读取 `SKILL.md` 中的流程与命令调用本目录下的脚本。

## 功能特点

- **多平台支持**：YouTube、哔哩哔哩（B 站）
- **智能字幕提取**：优先官方字幕 / CC
- **语音转文字**：无字幕时使用 Whisper（本地或 API）
- **时间戳标注**：转录可带时间戳，便于定位
- **结构化总结**：Markdown 模板见 `SKILL.md`
- **问答支持**：基于转录内容回答

## 安装

### 1. 安装依赖

```bash
# macOS（示例）
brew install yt-dlp ffmpeg

# Windows（示例）
# winget install yt-dlp
# winget install ffmpeg

# Python
pip install openai

# 可选：本地 Whisper
pip install openai-whisper
```

### 2. 放入 Cursor 项目

将本 skill 目录放在项目中的：

`.cursor/skills/video-summarizer/`（或任意子目录名，只要内含 `SKILL.md`）

Cursor 会从 `.cursor/skills/` 加载项目级 Agent Skills。

### 3. 配置环境变量（可选）

使用 OpenAI Whisper API 时：

```bash
# macOS / Linux
export OPENAI_API_KEY="your-api-key"

# Windows PowerShell
$env:OPENAI_API_KEY = "your-api-key"
```

## 使用方法

在 Cursor 对话中直接提供链接与需求，例如：

```
总结这个视频 https://www.youtube.com/watch?v=xxxxx
```

```
帮我归纳这个 B站教程的方法 https://www.bilibili.com/video/BVxxxxx
```

Agent 应按 `SKILL.md` 在终端执行脚本、读取 `output/transcript.txt` 后生成总结。

## 目录结构

```
video-summarizer/
├── SKILL.md              # Skill 核心定义（Cursor 读取）
├── README.md             # 说明文档
├── scripts/
│   ├── download.py
│   ├── extract_subtitles.py
│   ├── transcribe.py
│   ├── setup_check.py
│   └── utils.py
├── references/
│   ├── prompt_templates.md
│   └── platform_notes.md
├── assets/
└── output/               # 运行产物（建议加入 .gitignore）
```

## B 站登录与 Cookie

部分视频需登录态字幕，可参考 `SKILL.md` 中的 `--cookies-from-browser`，或将导出的 cookies 放到 skill 约定路径（见 `scripts/download.py` 说明）。

## 总结保存位置

默认建议在**工作区**内目录（如 `video-summaries/`），具体以 `SKILL.md` 为准；勿依赖其他产品专属路径。

## 依赖说明

| 依赖 | 用途 | 必需 |
|------|------|------|
| yt-dlp | 视频/字幕下载 | 是 |
| ffmpeg | 音频处理 | 是 |
| openai | Whisper API | 可选 |
| openai-whisper | 本地转录 | 可选 |

## License

MIT
