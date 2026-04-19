#!/usr/bin/env python3
"""
语音转文字脚本 - OpenAI Whisper API，或本机 faster-whisper / openai-whisper。

模式来源优先级：
  1) 命令行 --local / --api 显式指定
  2) config.json 中 whisper_mode（api | local | disabled）
  3) 无配置且未指定时：默认走 API（需 OPENAI_API_KEY）

本机引擎（whisper_mode=local）：
  - whisper_backend=faster → faster-whisper（推荐，已 pip install faster-whisper 时）
  - whisper_backend=openai → openai-whisper
  - 未配置 → 能 import faster_whisper 则用 faster，否则 openai-whisper
"""

import argparse
import os
import json
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = SKILL_ROOT / "config.json"


def load_skill_config() -> dict:
    """读取与 SKILL.md 同级的 config.json；不存在或损坏则返回空 dict。"""
    if not CONFIG_PATH.is_file():
        return {}
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def resolve_whisper_mode(args, cfg: dict) -> str:
    """
    返回 'local' | 'api' | 'disabled'。
    """
    if args.local:
        return "local"
    if args.api:
        return "api"

    raw = (cfg.get("whisper_mode") or "").strip().lower()
    if raw in ("local", "api", "disabled"):
        return raw
    if raw in ("off", "none"):
        return "disabled"

    # 无有效配置：保持旧行为（未传 --local 时走 API）
    return "api"


def resolve_api_key(cfg: dict, args) -> str | None:
    if getattr(args, "api_key", None):
        return args.api_key
    key = (cfg.get("openai_api_key") or "").strip()
    if key:
        return key
    return os.environ.get("OPENAI_API_KEY")


def resolve_model(cfg: dict, args) -> str:
    m = (cfg.get("whisper_model") or "").strip()
    if m:
        return m
    return args.model


def resolve_language(cfg: dict, args) -> str | None:
    if args.language:
        return args.language
    lang = (cfg.get("language") or "").strip()
    return lang or None


def resolve_local_backend(cfg: dict, args) -> str:
    """
    返回 'faster' | 'openai'。
    """
    cli = getattr(args, "backend", None)
    if cli:
        c = cli.strip().lower()
        if c in ("faster", "faster_whisper", "ct2"):
            return "faster"
        if c in ("openai", "openai_whisper", "whisper"):
            return "openai"

    raw = (cfg.get("whisper_backend") or cfg.get("local_whisper_backend") or "").strip().lower()
    if raw in ("faster_whisper", "faster", "ct2"):
        return "faster"
    if raw in ("openai_whisper", "openai", "whisper"):
        return "openai"

    try:
        import faster_whisper  # noqa: F401
        return "faster"
    except ImportError:
        return "openai"


def normalize_model_for_faster(model: str) -> str:
    """faster-whisper 无 turbo；常见名映射。"""
    m = (model or "base").strip().lower()
    if m == "turbo":
        return "base"
    return m


def find_audio_files(directory: str) -> list:
    """在目录中查找音频文件"""
    path = Path(directory)
    patterns = ['*.m4a', '*.mp3', '*.wav', '*.webm', '*.opus', '*.ogg']

    files = []
    for pattern in patterns:
        files.extend(path.glob(pattern))

    return sorted(files)


def get_file_size_mb(file_path: str) -> float:
    """获取文件大小（MB）"""
    return os.path.getsize(file_path) / (1024 * 1024)


def split_audio(input_path: str, output_dir: str, max_size_mb: int = 24) -> list:
    """
    将大音频文件分割成小段
    OpenAI Whisper API 限制 25MB
    """
    import subprocess

    file_size = get_file_size_mb(input_path)

    if file_size <= max_size_mb:
        return [input_path]

    print(f"音频文件 {file_size:.1f}MB 超过限制，正在分割...")

    # 使用 ffmpeg 分割
    # 估算每段时长（假设 128kbps）
    duration_per_chunk = int(max_size_mb * 8 / 0.128)  # 秒

    output_pattern = os.path.join(output_dir, 'chunk_%03d.m4a')

    cmd = [
        'ffmpeg', '-i', input_path,
        '-f', 'segment',
        '-segment_time', str(duration_per_chunk),
        '-c', 'copy',
        output_pattern,
        '-y'
    ]

    subprocess.run(cmd, capture_output=True)

    chunks = sorted(Path(output_dir).glob('chunk_*.m4a'))
    return [str(c) for c in chunks]


def transcribe_with_api(audio_path: str, api_key: str, language: str = None) -> str:
    """使用 OpenAI Whisper API 转录"""
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError("请安装 openai 包: pip install openai")

    client = OpenAI(api_key=api_key)

    with open(audio_path, 'rb') as audio_file:
        kwargs = {
            'model': 'whisper-1',
            'file': audio_file,
            'response_format': 'text'
        }
        if language:
            kwargs['language'] = language

        transcript = client.audio.transcriptions.create(**kwargs)

    return transcript


def format_timestamp(seconds: float) -> str:
    """将秒数转换为 MM:SS 格式"""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes:02d}:{secs:02d}"


def transcribe_with_faster_whisper(
    audio_path: str,
    model: str,
    language: str | None,
    timestamps: bool,
) -> str:
    """使用 faster-whisper（CTranslate2）转录。"""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise ImportError("请安装: pip install faster-whisper")

    model = normalize_model_for_faster(model)
    print(f"加载 faster-whisper 模型: {model}")
    wm = WhisperModel(model, device="auto", compute_type="auto")
    print(f"转录音频: {audio_path}")
    segments_iter, _info = wm.transcribe(
        audio_path,
        language=language if language else None,
        beam_size=5,
    )

    if timestamps:
        lines = []
        for seg in segments_iter:
            t = seg.text.strip()
            if t:
                lines.append(f"[{format_timestamp(seg.start)}] {t}")
        return "\n".join(lines)

    parts = []
    for seg in segments_iter:
        t = seg.text.strip()
        if t:
            parts.append(t)
    return "\n".join(parts)


def transcribe_with_openai_whisper(audio_path: str, model: str = "turbo", timestamps: bool = False) -> str:
    """使用 openai-whisper 官方包转录。"""
    try:
        import whisper
    except ImportError:
        raise ImportError("请安装 openai-whisper: pip install openai-whisper")

    print(f"加载 openai-whisper 模型: {model}")
    model_obj = whisper.load_model(model)
    print(f"转录音频: {audio_path}")
    result = model_obj.transcribe(audio_path)

    if timestamps and "segments" in result:
        lines = []
        for seg in result["segments"]:
            ts = format_timestamp(seg["start"])
            text = seg["text"].strip()
            if text:
                lines.append(f"[{ts}] {text}")
        return "\n".join(lines)
    return result["text"]


def transcribe_local(
    audio_path: str,
    model: str,
    language: str | None,
    timestamps: bool,
    backend: str,
) -> str:
    if backend == "faster":
        return transcribe_with_faster_whisper(audio_path, model, language, timestamps)
    return transcribe_with_openai_whisper(audio_path, model, timestamps=timestamps)


def transcribe(
    input_dir: str,
    output_path: str,
    *,
    mode: str,
    api_key: str | None,
    model: str,
    language: str | None,
    timestamps: bool,
    mode_source: str,
    local_backend: str | None = None,
) -> dict:
    """
    转录音频文件

    Args:
        mode: 'local' | 'api'
        local_backend: 'faster' | 'openai'，仅 local 模式
    """
    audio_files = find_audio_files(input_dir)

    if not audio_files:
        return {'success': False, 'error': f'未找到音频文件，目录: {input_dir}'}

    audio_path = audio_files[0]
    print(f"使用音频文件: {audio_path}")

    output_dir = Path(output_path).parent
    output_dir.mkdir(parents=True, exist_ok=True)

    transcripts = []

    try:
        if mode == "local":
            text = transcribe_local(
                str(audio_path),
                model,
                language,
                timestamps,
                local_backend or "openai",
            )
            transcripts.append(text)
        else:
            if not api_key:
                return {
                    'success': False,
                    'error': (
                        'API 模式需要 OpenAI Key：请在 config.json 设置 openai_api_key、'
                        '或设置环境变量 OPENAI_API_KEY、或使用 --api-key；'
                        '也可改用 whisper_mode=local 或命令行 --local'
                    ),
                }

            chunks = split_audio(str(audio_path), str(output_dir))

            for i, chunk in enumerate(chunks):
                print(f"转录片段 {i + 1}/{len(chunks)}: {chunk}")
                text = transcribe_with_api(chunk, api_key, language)
                if not isinstance(text, str):
                    text = str(text)
                transcripts.append(text)

            for chunk in chunks:
                if 'chunk_' in chunk:
                    try:
                        os.remove(chunk)
                    except OSError:
                        pass

        full_text = '\n'.join(transcripts)
        Path(output_path).write_text(full_text, encoding='utf-8')

        out = {
            'success': True,
            'input': str(audio_path),
            'output': output_path,
            'char_count': len(full_text),
            'mode': mode,
            'mode_source': mode_source,
            'config_path': str(CONFIG_PATH) if CONFIG_PATH.is_file() else None,
        }
        if mode == "local" and local_backend:
            out['local_backend'] = (
                'faster_whisper' if local_backend == 'faster' else 'openai_whisper'
            )
        return out

    except Exception as e:
        return {'success': False, 'error': str(e)}


def main():
    parser = argparse.ArgumentParser(
        description='语音转文字（默认读取上级目录 config.json 的 whisper_mode）'
    )
    parser.add_argument('--input-dir', required=True, help='包含音频文件的目录')
    parser.add_argument('--output', required=True, help='输出文本文件路径')
    parser.add_argument('--api-key', help='OpenAI API key（覆盖配置与环境变量）')
    parser.add_argument('--local', action='store_true', help='强制使用本机 Whisper（覆盖配置）')
    parser.add_argument('--api', action='store_true', help='强制使用 OpenAI API（覆盖配置）')
    parser.add_argument('--model', default='turbo', help='本地模型名；可被配置 whisper_model 覆盖')
    parser.add_argument(
        '--backend',
        choices=['faster', 'openai'],
        help='本机引擎：faster=faster-whisper，openai=openai-whisper（覆盖配置 whisper_backend）',
    )
    parser.add_argument('--language', help='语言代码（如 zh, en）；未指定时用配置 language')
    parser.add_argument('--timestamps', action='store_true', help='输出带时间戳的格式')

    args = parser.parse_args()

    cfg = load_skill_config()
    resolved = resolve_whisper_mode(args, cfg)

    if args.local or args.api:
        mode_source = 'cli'
    elif (cfg.get("whisper_mode") or "").strip():
        mode_source = 'config'
    else:
        mode_source = 'default'

    if resolved == "disabled":
        print(json.dumps({
            'success': False,
            'error': (
                f'config.json 中 whisper_mode 为 disabled。请改为 api 或 local，'
                f'或使用 --local / --api 覆盖。配置文件: {CONFIG_PATH}'
            ),
        }, indent=2, ensure_ascii=False))
        sys.exit(1)

    mode = "local" if resolved == "local" else "api"
    api_key = resolve_api_key(cfg, args)
    model = resolve_model(cfg, args)
    language = resolve_language(cfg, args)
    local_backend = resolve_local_backend(cfg, args) if mode == "local" else None

    result = transcribe(
        args.input_dir,
        args.output,
        mode=mode,
        api_key=api_key,
        model=model,
        language=language,
        timestamps=args.timestamps,
        mode_source=mode_source,
        local_backend=local_backend,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()
