"""AI 语音助手 — 启动入口（用于打包和直接运行）"""

import sys
import os

# 将项目根目录加入 Python 路径
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# 模型下载镜像
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

# SSL 兼容（faster-whisper 下载）
import ssl
try:
    ssl._create_default_https_context = ssl._create_unverified_context
except AttributeError:
    pass


def main():
    from app.ui_main import run
    run()


if __name__ == "__main__":
    main()
