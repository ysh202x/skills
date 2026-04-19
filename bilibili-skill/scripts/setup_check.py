#!/usr/bin/env python3
"""
依赖检查脚本 - 验证所需工具是否已安装
"""

import json
import shutil
import subprocess
import sys

from utils import get_ytdlp_invocation


def check_command(cmd: str, version_flag: str = '--version') -> dict:
    """检查命令是否可用"""
    path = shutil.which(cmd)
    if not path:
        return {'installed': False, 'command': cmd}

    try:
        result = subprocess.run([cmd, version_flag],
                                capture_output=True, text=True, timeout=5)
        version = result.stdout.strip() or result.stderr.strip()
        # 取第一行
        version = version.split('\n')[0][:100]
        return {'installed': True, 'command': cmd, 'path': path, 'version': version}
    except Exception:
        return {'installed': True, 'command': cmd, 'path': path, 'version': 'unknown'}


def check_ytdlp() -> dict:
    """PATH 中的 yt-dlp，或当前 Python 的 python -m yt_dlp。"""
    inv = get_ytdlp_invocation()
    if not inv:
        return {'installed': False, 'command': 'yt-dlp'}
    try:
        result = subprocess.run(
            inv + ['--version'],
            capture_output=True,
            text=True,
            timeout=15,
        )
        version = (result.stdout or result.stderr or '').strip().split('\n')[0][:100]
        label = ' '.join(inv) if len(inv) > 1 else inv[0]
        return {
            'installed': True,
            'command': label,
            'path': label,
            'version': version or 'unknown',
        }
    except Exception:
        return {'installed': True, 'command': 'yt-dlp', 'version': 'unknown'}


def check_python_package(import_name: str, label: str | None = None) -> dict:
    """检查 Python 包是否已安装（import_name 为 import 时使用的模块名）。"""
    name = label or import_name
    try:
        __import__(import_name)
        return {'installed': True, 'package': name}
    except ImportError:
        return {'installed': False, 'package': name}


def main():
    results = {
        'commands': {},
        'python_packages': {},
        'all_ok': True,
        'missing': []
    }

    # 必需的命令行工具（yt-dlp 单独检测：支持 pip 安装但不在 PATH）
    required_commands_ffmpeg = [
        ('ffmpeg', '-version'),
    ]

    # 可选的命令行工具
    optional_commands = [
        ('ffprobe', '-version'),
    ]

    # 可选的 Python 包（仅 Whisper 转录需要；纯下载+字幕不必装）
    optional_packages = [
        ('openai', 'openai'),  # OpenAI Whisper API
        ('whisper', 'whisper'),  # 本机 openai-whisper
        ('faster_whisper', 'faster_whisper'),  # 本机 faster-whisper（transcribe.py 默认优先）
    ]

    print("=== 视频总结 Skill 依赖检查 ===\n")

    # 检查命令行工具
    print("必需的命令行工具:")
    ytdlp_result = check_ytdlp()
    results['commands']['yt-dlp'] = ytdlp_result
    status = "OK" if ytdlp_result['installed'] else "MISSING"
    print(f"  yt-dlp: {status}")
    if ytdlp_result.get('version'):
        print(f"    方式: {ytdlp_result.get('command', 'yt-dlp')}")
        print(f"    版本: {ytdlp_result['version']}")
    if not ytdlp_result['installed']:
        results['all_ok'] = False
        results['missing'].append('yt-dlp')

    for cmd, flag in required_commands_ffmpeg:
        result = check_command(cmd, flag)
        results['commands'][cmd] = result
        status = "OK" if result['installed'] else "MISSING"
        print(f"  {cmd}: {status}")
        if result.get('version'):
            print(f"    版本: {result['version']}")
        if not result['installed']:
            results['all_ok'] = False
            results['missing'].append(cmd)

    print("\n可选的命令行工具:")
    for cmd, flag in optional_commands:
        result = check_command(cmd, flag)
        results['commands'][cmd] = result
        status = "OK" if result['installed'] else "未安装"
        print(f"  {cmd}: {status}")

    # 检查 Python 包（转录用）
    print("\n可选的 Python 包 (Whisper 转录；不做转录可跳过):")
    for item in optional_packages:
        if isinstance(item, tuple):
            imp_name, disp = item
        else:
            imp_name = disp = item
        result = check_python_package(imp_name, disp)
        results['python_packages'][disp] = result
        status = "OK" if result['installed'] else "未安装"
        print(f"  {disp}: {status}")

    # 检查环境变量
    import os
    print("\n环境变量:")
    api_key = os.environ.get('OPENAI_API_KEY')
    if api_key:
        print(f"  OPENAI_API_KEY: 已设置 ({api_key[:8]}...)")
        results['openai_api_key'] = True
    else:
        print("  OPENAI_API_KEY: 未设置 (Whisper API 需要)")
        results['openai_api_key'] = False

    # 总结
    print("\n=== 检查结果 ===")
    if results['all_ok']:
        print("所有必需依赖已安装!")
    else:
        print(f"缺少以下依赖: {', '.join(results['missing'])}")
        print("\n安装命令:")
        if 'yt-dlp' in results['missing']:
            print("  pip install yt-dlp")
            print("  （安装后无需加入 PATH，脚本会使用 python -m yt_dlp）")
        if 'ffmpeg' in results['missing']:
            print("  brew install ffmpeg")
        if 'python:openai' in results['missing']:
            print("  pip install openai  # 仅 Whisper API 需要")

    if not results['openai_api_key']:
        print("\n提示: 如果要使用 Whisper API 转录，请设置 OPENAI_API_KEY:")
        print("  export OPENAI_API_KEY='sk-...'")

    # 输出 JSON 结果
    print("\n" + json.dumps(results, indent=2))

    sys.exit(0 if results['all_ok'] else 1)


if __name__ == '__main__':
    main()
