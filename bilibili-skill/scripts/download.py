#!/usr/bin/env python3
"""
视频下载脚本 - 支持 YouTube 和 B站
使用 yt-dlp 下载视频/音频和字幕
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from utils import get_ytdlp_invocation


def _cookie_input_mode(cookies_path: str) -> str:
    """
    netscape = yt-dlp --cookies 可用的 Netscape 格式
    raw_header = 浏览器里复制的一整段 key=value; ...（用 --add-header Cookie:）
    """
    try:
        raw = Path(cookies_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "missing"
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        return "empty"
    first = lines[0]
    parts = first.split("\t")
    if len(parts) >= 7 and first.lstrip().startswith("."):
        return "netscape"
    if "=" in first and (";" in raw or "SESSDATA" in raw or "buvid" in raw.lower()):
        return "raw_header"
    return "netscape"


def _apply_cookies_to_cmd(cmd: list, cookies_file: str | None, platform: str) -> None:
    """向 yt-dlp 命令追加 Cookie：支持 Netscape 文件或原始 Cookie 字符串文件。"""
    if not cookies_file or not os.path.exists(cookies_file):
        return
    mode = _cookie_input_mode(cookies_file)
    if mode in ("missing", "empty"):
        return
    if mode == "netscape":
        cmd.extend(["--cookies", cookies_file])
        return
    cookie_val = Path(cookies_file).read_text(encoding="utf-8", errors="replace")
    cookie_val = " ".join(cookie_val.split())
    cmd.extend(["--add-header", f"Cookie:{cookie_val}"])
    if platform == "bilibili":
        cmd.extend(
            [
                "--add-header",
                "Referer:https://www.bilibili.com/",
                "--extractor-args",
                "bilibili:player_client=android",
            ]
        )


def detect_platform(url: str) -> str:
    """检测视频平台"""
    url = url.lower()
    if 'youtube.com' in url or 'youtu.be' in url:
        return 'youtube'
    elif 'bilibili.com' in url or 'b23.tv' in url:
        return 'bilibili'
    else:
        return 'unknown'


def download_video(url: str, output_dir: str, cookies_file: str = None,
                   cookies_from_browser: str = None, audio_only: bool = True) -> dict:
    """
    下载视频/音频和字幕

    Returns:
        dict: 包含下载结果信息的字典
    """
    platform = detect_platform(url)
    output_template = os.path.join(output_dir, '%(id)s.%(ext)s')

    ytdlp = get_ytdlp_invocation()
    if not ytdlp:
        return {
            'platform': platform,
            'success': False,
            'output_dir': output_dir,
            'stdout': '',
            'stderr': '未找到 yt-dlp：请 pip install yt-dlp，或将 Python Scripts 加入 PATH。',
            'files': [],
        }

    # 基础命令（yt-dlp 或 python -m yt_dlp）
    cmd = ytdlp + [
        '--write-info-json',            # 保存视频信息
        '--write-subs',                  # 下载字幕
        '--write-auto-subs',             # 下载自动生成的字幕
        '--sub-langs', 'zh.*,zh-Hans,zh-Hant,en.*,en',  # 字幕语言优先级
        '--convert-subs', 'srt',         # 转换为 SRT 格式
        '-o', output_template,
    ]

    # 音频模式
    if audio_only:
        cmd.extend([
            '-x',                        # 提取音频
            '--audio-format', 'm4a',     # 音频格式
            '--audio-quality', '0',      # 最佳音质
        ])

    # Cookies：浏览器导出 Netscape 文件，或复制整段 Cookie 字符串存成 .txt
    if cookies_from_browser:
        cmd.extend(['--cookies-from-browser', cookies_from_browser])
    else:
        _apply_cookies_to_cmd(cmd, cookies_file, platform)

    # B站特殊处理
    if platform == 'bilibili':
        # 排除弹幕，只要字幕
        cmd[cmd.index('--sub-langs') + 1] = 'all,-danmaku'

    cmd.append(url)

    def _safe_cmd_repr(c):
        out = []
        i = 0
        while i < len(c):
            if c[i] == "--add-header" and i + 1 < len(c) and c[i + 1].lower().startswith("cookie:"):
                out.append("--add-header")
                out.append("Cookie:<已隐藏>")
                i += 2
            else:
                out.append(c[i])
                i += 1
        return " ".join(out)

    print(f"执行命令: {_safe_cmd_repr(cmd)}")

    # 执行下载
    result = subprocess.run(cmd, capture_output=True, text=True)

    # 解析结果
    output_info = {
        'platform': platform,
        'success': result.returncode == 0,
        'output_dir': output_dir,
        'stdout': result.stdout,
        'stderr': result.stderr,
        'files': []
    }

    # 查找生成的文件
    if result.returncode == 0:
        output_info['files'] = [str(f) for f in Path(output_dir).glob('*') if f.is_file()]

    return output_info


def main():
    parser = argparse.ArgumentParser(description='下载视频/音频和字幕')
    parser.add_argument('--url', required=True, help='视频 URL')
    parser.add_argument('--output', required=True, help='输出目录')
    parser.add_argument('--cookies', help='Cookies 文件路径')
    parser.add_argument('--cookies-from-browser', help='从浏览器读取 cookies (chrome/firefox/edge/safari)')
    parser.add_argument('--video', action='store_true', help='下载视频而非仅音频')

    args = parser.parse_args()

    # 确保输出目录存在
    os.makedirs(args.output, exist_ok=True)

    result = download_video(
        url=args.url,
        output_dir=args.output,
        cookies_file=args.cookies,
        cookies_from_browser=args.cookies_from_browser,
        audio_only=not args.video
    )

    # 输出结果
    print(json.dumps(result, indent=2, default=str, ensure_ascii=False))

    sys.exit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()
