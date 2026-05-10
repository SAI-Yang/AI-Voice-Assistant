"""AI 语音助手桌面版 — 应用入口

使用方式：
    python -m app.main          # 从项目根目录运行
    python app/main.py          # 同上
"""

import sys
import os

# 将项目根目录加入 Python 路径
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# 模型下载镜像
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

# SSL 上下文（faster-whisper 下载证书兼容）
import ssl
try:
    ssl._create_default_https_context = ssl._create_unverified_context
except AttributeError:
    pass


def main():
    """应用入口"""
    # 导入 UI 主模块（延迟加载，确保路径先设置）
    from app.ui_main import run
    run()


if __name__ == "__main__":
    main()
