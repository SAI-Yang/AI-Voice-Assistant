"""PyInstaller 打包脚本

用法:
    python build.py              # 默认打包
    python build.py --console    # 带控制台窗口（调试用）

输出位置:
    dist/AI语音助手/
"""

import os
import sys
import shutil
import site
import subprocess
from pathlib import Path


def find_tcl():
    """查找 Tcl/Tk 库路径"""
    # 尝试从 customtkinter 所在的环境查找
    try:
        import tkinter
        tcl_dir = os.path.join(os.path.dirname(tkinter.__file__), "..", "..", "tcl")
        tcl_dir = os.path.abspath(tcl_dir)
        if os.path.isdir(tcl_dir):
            # 找 tcl8.6 和 tk8.6
            for name in os.listdir(tcl_dir):
                if name.startswith("tcl"):
                    tcl_path = os.path.join(tcl_dir, name)
                    if os.path.isdir(tcl_path):
                        return tcl_dir
        # 另一种路径结构
        import _tkinter
        tk_file = _tkinter.__file__
        base = os.path.dirname(os.path.dirname(tk_file))
        candidate = os.path.join(base, "tcl")
        if os.path.isdir(candidate):
            return candidate
    except Exception:
        pass
    return None


def build():
    """执行打包"""
    dist_dir = Path(__file__).parent / "dist"
    icon_path = Path(__file__).parent / "config" / "icon.png"
    app_name = "AI语音助手"

    # 清理旧的打包
    if dist_dir.exists():
        print(f"清理旧打包目录: {dist_dir}")
        shutil.rmtree(dist_dir, ignore_errors=True)

    # 基础参数
    console_mode = "--console" in sys.argv
    args = [
        sys.executable, "-m", "PyInstaller",
        "--name", app_name,
        "--distpath", str(dist_dir),
        "--workpath", str(dist_dir / "_build"),
        "--specpath", str(dist_dir),
        "--noconfirm",
    ]

    # 图标
    if icon_path.exists():
        args.extend(["--icon", str(icon_path)])
    else:
        print("[提示] 未找到图标文件，使用默认图标")
        print(f"       期望路径: {icon_path}")

    # 窗口模式
    if not console_mode:
        args.append("--windowed")
    else:
        args.append("--console")

    # 数据文件 — 配置文件
    config_dir = Path(__file__).parent / "config"
    args.extend(["--add-data", f"{config_dir}{os.pathsep}config"])

    # 隐藏导入（faster-whisper 动态加载）
    hidden_imports = [
        "faster_whisper",
        "faster_whisper.transcribe",
        "faster_whisper.audio",
        "ctranslate2",
        "openai",
        "pyaudio",
        "numpy",
        "customtkinter",
        "edge_tts",
        "keyboard",
    ]
    for mod in hidden_imports:
        args.extend(["--hidden-import", mod])

    # 排除不需要的
    args.extend(["--exclude-module", "matplotlib"])
    args.extend(["--exclude-module", "notebook"])
    args.extend(["--exclude-module", "jupyter"])

    # 主入口
    args.append(str(Path(__file__).parent / "run.py"))

    print("=" * 60)
    print(f"打包: {app_name}")
    print(f"模式: {'控制台' if console_mode else '窗口'}")
    print(f"输出: {dist_dir / app_name}")
    print("=" * 60)

    # 运行 PyInstaller
    result = subprocess.run(args, cwd=Path(__file__).parent)
    if result.returncode != 0:
        print(f"[错误] PyInstaller 打包失败，返回码: {result.returncode}")
        sys.exit(1)

    # 复制配置文件
    print("\n[打包完成]")
    print(f"输出目录: {dist_dir / app_name}")
    print(f"运行: {(dist_dir / app_name / f'{app_name}.exe')}")

    # 清理临时目录
    build_dir = dist_dir / "_build"
    if build_dir.exists():
        shutil.rmtree(build_dir, ignore_errors=True)
        print(f"已清理临时目录: {build_dir}")


if __name__ == "__main__":
    build()
