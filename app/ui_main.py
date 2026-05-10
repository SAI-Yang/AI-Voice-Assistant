"""AI 语音助手 — 主界面"""

import json
import os
import sys
import threading
import time
from pathlib import Path
from datetime import datetime
from typing import Optional

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from .llm_engine import LLMEngine
from .voice_engine import VoiceEngine
from .tts_engine import TTSEngine
from .audio_handler import AudioHandler
from .ui_settings import SettingsDialog, load_config

# ── 路径常量 ──
ROOT_DIR = Path(__file__).parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "config.json"
ICON_PATH = ROOT_DIR / "config" / "icon.png"

# ── 主题色 ──
USER_BUBBLE_COLOR = "#2b5278"
ASSISTANT_BUBBLE_COLOR = "#3a3a3a"
BG_COLOR = "#1a1a2e"
SIDEBAR_COLOR = "#16213e"
CHAT_BG = "#0f0f23"
INPUT_BG = "#1e1e36"
ACCENT_COLOR = "#4fc3f7"


class ChatBubble(ctk.CTkFrame):
    """对话气泡组件"""

    def __init__(self, master, text: str, is_user: bool = True,
                 timestamp: str = "", **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.grid_columnconfigure(0 if is_user else 1, weight=1)

        # 时间戳
        ts = timestamp or datetime.now().strftime("%H:%M")
        ts_color = "#666666"

        # 角色标签
        role_text = "你" if is_user else "AI"
        role_color = ACCENT_COLOR if is_user else "#aaaaaa"

        # 角色 + 时间
        header = ctk.CTkLabel(
            self, text=f"{role_text}  {ts}",
            font=("Microsoft YaHei", 10), text_color=role_color,
            anchor="e" if is_user else "w")
        header.grid(row=0, column=0 if is_user else 1, columnspan=2,
                     padx=(10 if is_user else 60, 60 if is_user else 10),
                     pady=(4, 0), sticky="e" if is_user else "w")

        # 气泡
        bubble = ctk.CTkFrame(
            self, fg_color=USER_BUBBLE_COLOR if is_user else ASSISTANT_BUBBLE_COLOR,
            corner_radius=12)
        bubble.grid(row=1, column=0 if is_user else 1,
                     padx=(10 if is_user else 60, 60 if is_user else 10),
                     sticky="e" if is_user else "w")
        bubble.grid_columnconfigure(0, weight=1)

        # 文本内容（支持选择复制）
        self.text_label = ctk.CTkLabel(
            bubble, text=text,
            font=("Microsoft YaHei", 13),
            text_color="#ffffff",
            wraplength=400,
            justify="left",
            anchor="w",
        )
        self.text_label.grid(row=0, column=0, padx=14, pady=10, sticky="w")

    def update_text(self, text: str):
        """流式更新文本"""
        self.text_label.configure(text=text)


class MainWindow(ctk.CTk):
    """AI 语音助手主窗口"""

    def __init__(self):
        super().__init__()

        # ── 窗口设置 ──
        self.title("AI 语音助手")
        self.geometry("900x640")
        self.minsize(700, 500)

        # 置中
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - 900) // 2
        y = (sh - 640) // 2
        self.geometry(f"+{x}+{y}")

        # ── 加载配置 ──
        self.config = load_config()

        # ── 初始化引擎 ──
        self.llm = LLMEngine(self.config.get("llm", {}))
        self.tts = TTSEngine(self.config.get("tts", {}))
        self.audio = AudioHandler()
        self.voice = VoiceEngine(
            model_size=self.config.get("voice", {}).get("model_size", "base"),
            language=self.config.get("voice", {}).get("language", "zh"),
            vad_threshold=self.config.get("voice", {}).get("vad_threshold", 0.5),
        )

        # ── 状态变量 ──
        self.is_recording = False
        self.tts_enabled = self.config.get("tts", {}).get("enabled", True)
        self.current_conversation_id = 0
        self.conversations = {0: []}  # id -> message list
        self.conversation_titles = {0: "新对话"}
        self.message_id_counter = 0
        self.current_stream_text = ""
        self.is_streaming = False
        self._last_assistant_bubble = None  # 当前流式输出的气泡引用

        # 系统托盘
        self.tray_icon = None
        self.tray_thread = None

        # ── 构建 UI ──
        self._build_ui()

        # ── 全局热键 ──
        self._setup_hotkeys()

        # ── 系统托盘 ──
        self._setup_tray()

        # ── 窗口关闭事件 ──
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # ── 欢迎消息 ──
        self._add_message("你好！我是 AI 语音助手。可以直接输入文字对话，"
                          "或点击 🎤 按钮使用语音输入。", is_user=False)

        # 检查 API Key
        if not self.config.get("llm", {}).get("api_key"):
            self._add_message(
                "⚠️ 检测到未配置 API Key。请点击右上角 ⚙️ 设置按钮配置 API。",
                is_user=False)

    # ══════════════════════════════════════════
    #  UI 构建
    # ══════════════════════════════════════════

    def _build_ui(self):
        """构建主界面布局"""
        self.grid_columnconfigure(0, weight=0)   # 左侧边栏
        self.grid_columnconfigure(1, weight=1)   # 主区域
        self.grid_rowconfigure(0, weight=1)

        # ── 左侧边栏 ──
        self._build_sidebar()

        # ── 主区域 ──
        self._build_main_area()

    def _build_sidebar(self):
        """构建左侧对话列表"""
        self.sidebar = ctk.CTkFrame(self, width=180, fg_color=SIDEBAR_COLOR, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nswe")
        self.sidebar.grid_propagate(False)

        # 标题
        title = ctk.CTkLabel(
            self.sidebar, text="💬 对话列表",
            font=("Microsoft YaHei", 14, "bold"),
            text_color="#ffffff")
        title.grid(row=0, column=0, padx=12, pady=(14, 8), sticky="w")

        # 新建对话按钮
        self.new_conv_btn = ctk.CTkButton(
            self.sidebar, text="+ 新对话",
            font=("Microsoft YaHei", 12),
            fg_color=ACCENT_COLOR, hover_color="#039be5",
            text_color="#000000",
            height=32,
            command=self._new_conversation)
        self.new_conv_btn.grid(row=1, column=0, padx=12, pady=(0, 6), sticky="ew")

        # 对话列表容器
        self.conv_list_frame = ctk.CTkScrollableFrame(
            self.sidebar, fg_color="transparent", corner_radius=0)
        self.conv_list_frame.grid(row=2, column=0, padx=4, pady=4, sticky="nsew")
        self.sidebar.grid_rowconfigure(2, weight=1)
        self.conv_buttons = {}

        # 初始对话按钮
        self._add_conv_button(0, "新对话")

    def _build_main_area(self):
        """构建主聊天区域"""
        main = ctk.CTkFrame(self, fg_color=CHAT_BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)

        # ── 顶部栏 ──
        header = ctk.CTkFrame(main, fg_color="#1a1a35", height=48, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        header.grid_propagate(False)

        ctk.CTkLabel(
            header, text="AI 语音助手",
            font=("Microsoft YaHei", 16, "bold"),
            text_color="#ffffff",
        ).grid(row=0, column=0, padx=16, pady=8, sticky="w")

        # 设置按钮
        self.settings_btn = ctk.CTkButton(
            header, text="⚙️", width=36, height=32,
            font=("Segoe UI Emoji", 16),
            fg_color="transparent", hover_color="#2a2a4a",
            command=self._open_settings)
        self.settings_btn.grid(row=0, column=1, padx=(0, 8), pady=8)

        # ── 对话气泡区域 ──
        self.chat_frame = ctk.CTkScrollableFrame(
            main, fg_color="transparent", corner_radius=0)
        self.chat_frame.grid(row=1, column=0, sticky="nsew")
        self.chat_frame.grid_columnconfigure(0, weight=1)

        # ── 底部输入区 ──
        input_area = ctk.CTkFrame(main, fg_color="#1c1c38", height=90, corner_radius=0)
        input_area.grid(row=2, column=0, sticky="ew")
        input_area.grid_columnconfigure(0, weight=1)
        input_area.grid_propagate(False)

        # 输入框
        self.input_text = ctk.CTkTextbox(
            input_area, height=44,
            font=("Microsoft YaHei", 13),
            fg_color=INPUT_BG,
            border_width=0,
            corner_radius=10,
            wrap="word")
        self.input_text.grid(row=0, column=0, padx=(12, 6), pady=(8, 8), sticky="ew")
        self.input_text.bind("<Return>", self._on_enter_key)
        self.input_text.bind("<Shift-Return>", lambda e: None)  # Allow Shift+Enter for newline

        # 发送按钮
        self.send_btn = ctk.CTkButton(
            input_area, text="发送", width=60, height=36,
            font=("Microsoft YaHei", 13),
            fg_color=ACCENT_COLOR, hover_color="#039be5",
            text_color="#000000",
            corner_radius=8,
            command=self._send_message)
        self.send_btn.grid(row=0, column=1, padx=4, pady=8)

        # 语音按钮
        voice_btn_text = "🎤"
        self.voice_btn = ctk.CTkButton(
            input_area, text=voice_btn_text, width=50, height=36,
            font=("Segoe UI Emoji", 18),
            fg_color="#3a3a5c", hover_color="#4a4a6c",
            corner_radius=8,
            command=self._toggle_voice)
        self.voice_btn.grid(row=0, column=2, padx=(4, 12), pady=8)

        # TTS 开关按钮
        self.tts_btn = ctk.CTkButton(
            input_area, text="🔊", width=36, height=36,
            font=("Segoe UI Emoji", 14),
            fg_color="#3a3a5c", hover_color="#4a4a6c",
            corner_radius=8,
            command=self._toggle_tts)
        self.tts_btn.grid(row=0, column=3, padx=(0, 12), pady=8)

    # ══════════════════════════════════════════
    #  对话气泡管理
    # ══════════════════════════════════════════

    def _add_message(self, text: str, is_user: bool = True, timestamp: str = "",
                     msg_id: int = None) -> int:
        """添加消息气泡，返回消息 ID"""
        if msg_id is None:
            self.message_id_counter += 1
            msg_id = self.message_id_counter

        # 存储
        conv = self.conversations.setdefault(self.current_conversation_id, [])
        conv.append({
            "id": msg_id,
            "text": text,
            "is_user": is_user,
            "timestamp": timestamp or datetime.now().strftime("%H:%M"),
        })

        # 气泡组件
        bubble = ChatBubble(
            self.chat_frame, text, is_user=is_user,
            timestamp=timestamp)
        bubble.grid(row=len(conv) - 1, column=0, padx=8, pady=3, sticky="ew")

        # 记录最后的 assistant 气泡（用于流式更新）
        if not is_user:
            self._last_assistant_bubble = bubble

        self.chat_frame.update_idletasks()
        self.chat_frame._parent_canvas.yview_moveto(1.0)
        return msg_id

    def _update_message(self, msg_id: int, text: str):
        """更新已有消息的文本（用于流式输出）"""
        conv = self.conversations.get(self.current_conversation_id, [])
        for msg in conv:
            if msg["id"] == msg_id:
                msg["text"] = text
                break

        # 更新气泡组件
        if self._last_assistant_bubble is not None:
            self._last_assistant_bubble.update_text(text)

    # ══════════════════════════════════════════
    #  对话管理
    # ══════════════════════════════════════════

    def _new_conversation(self):
        """新建对话"""
        self.current_conversation_id += 1
        self.conversations[self.current_conversation_id] = []
        self.conversation_titles[self.current_conversation_id] = f"对话 {self.current_conversation_id}"
        self.llm.clear_history()

        # 清除聊天界面
        for widget in self.chat_frame.winfo_children():
            widget.destroy()

        self._add_conv_button(self.current_conversation_id,
                              self.conversation_titles[self.current_conversation_id])

    def _switch_conversation(self, conv_id: int):
        """切换对话"""
        if conv_id == self.current_conversation_id:
            return
        self.current_conversation_id = conv_id

        # 重建对话历史气泡
        for widget in self.chat_frame.winfo_children():
            widget.destroy()

        conv = self.conversations.get(conv_id, [])
        for msg in conv:
            bubble = ChatBubble(
                self.chat_frame, msg["text"], is_user=msg["is_user"],
                timestamp=msg["timestamp"])
            bubble.grid(row=0, column=0, padx=8, pady=3, sticky="ew")

        # 高亮按钮
        self._refresh_conv_highlight()
        self.chat_frame.update_idletasks()
        self.chat_frame._parent_canvas.yview_moveto(1.0)

    def _add_conv_button(self, conv_id: int, title: str):
        """添加对话列表按钮"""
        btn = ctk.CTkButton(
            self.conv_list_frame,
            text=title,
            font=("Microsoft YaHei", 11),
            fg_color="transparent" if conv_id != self.current_conversation_id else "#2a2a4a",
            hover_color="#2a2a4a",
            text_color="#cccccc",
            anchor="w",
            height=32,
            command=lambda c=conv_id: self._switch_conversation(c))
        btn.grid(row=len(self.conv_buttons), column=0, padx=4, pady=2, sticky="ew")
        self.conv_buttons[conv_id] = btn

    def _refresh_conv_highlight(self):
        """刷新对话列表高亮"""
        for cid, btn in self.conv_buttons.items():
            btn.configure(
                fg_color="#2a2a4a" if cid == self.current_conversation_id else "transparent")

    # ══════════════════════════════════════════
    #  消息发送
    # ══════════════════════════════════════════

    def _send_message(self, text: str = None):
        """发送消息"""
        if self.is_streaming:
            return

        if text is None:
            text = self.input_text.get("0.0", "end").strip()
            if not text:
                return

        # 清空输入框
        self.input_text.delete("0.0", "end")

        # 添加用户气泡
        self._add_message(text, is_user=True)

        # AI 回复
        self._stream_response(text)

    def _stream_response(self, user_text: str):
        """流式获取 AI 回复"""
        self.is_streaming = True
        self.send_btn.configure(state="disabled", text="...")

        def _do_stream():
            msg_id = self.message_id_counter + 1
            self.after(0, lambda: self._add_message("▊", is_user=False, msg_id=msg_id))
            full_text = ""
            try:
                for chunk in self.llm.chat_stream(user_text):
                    full_text += chunk
                    self.after(0, lambda t=full_text + "▊": self._update_message(msg_id, t))
                # 移除光标
                self.after(0, lambda t=full_text: self._update_message(msg_id, t))
            except Exception as e:
                error_text = f"[错误] {str(e)}"
                self.after(0, lambda: self._update_message(msg_id, error_text))
                full_text = error_text

            # TTS 播报
            if self.tts_enabled and full_text:
                self.tts.speak(full_text)

            self.after(0, self._on_stream_done)

        threading.Thread(target=_do_stream, daemon=True).start()

    def _on_stream_done(self):
        """流式输出完成"""
        self.is_streaming = False
        self.send_btn.configure(state="normal", text="发送")

    # ══════════════════════════════════════════
    #  语音功能
    # ══════════════════════════════════════════

    def _toggle_voice(self):
        """切换录音状态"""
        if not self.voice.is_ready:
            self._add_message("⏳ 语音模型加载中，请稍候...", is_user=False)
            return

        if not self.is_recording:
            self._start_recording()
        else:
            self._stop_recording()

    def _start_recording(self):
        """开始录音"""
        self.is_recording = True
        self.voice_btn.configure(text="⏹", fg_color="#d32f2f")
        self.audio.start_recording()
        self._add_message("🎤 录音中...", is_user=False)

    def _stop_recording(self):
        """停止录音并识别"""
        self.is_recording = False
        self.voice_btn.configure(text="🎤", fg_color="#3a3a5c")
        audio_data = self.audio.stop_recording()

        duration = self.audio.get_duration(audio_data)
        if duration < 0.3:
            self._add_message("⏺️ 录音时间过短，已取消", is_user=False)
            return

        # 识别
        def _transcribe():
            text = self.voice.transcribe(audio_data)
            if text:
                self.after(0, lambda: self._send_message(text))
            else:
                self.after(0, lambda: self._add_message(
                    "⚠️ 未能识别到语音，请重试", is_user=False))
        threading.Thread(target=_transcribe, daemon=True).start()

    # ══════════════════════════════════════════
    #  TTS 控制
    # ══════════════════════════════════════════

    def _toggle_tts(self):
        """切换 TTS 开关"""
        self.tts_enabled = not self.tts_enabled
        self.tts.enabled = self.tts_enabled
        if self.tts_enabled:
            self.tts_btn.configure(text="🔊", fg_color="#3a3a5c")
        else:
            self.tts_btn.configure(text="🔇", fg_color="#555555")

    # ══════════════════════════════════════════
    #  设置
    # ══════════════════════════════════════════

    def _open_settings(self):
        """打开设置对话框"""
        SettingsDialog(self, self.config, on_save=self._on_settings_saved)

    def _on_settings_saved(self, new_config: dict):
        """设置保存回调"""
        self.config = new_config
        self.llm.update_config(new_config.get("llm", {}))
        self.tts.update_config(new_config.get("tts", {}))
        self.tts_enabled = new_config.get("tts", {}).get("enabled", True)
        if self.tts_enabled:
            self.tts_btn.configure(text="🔊", fg_color="#3a3a5c")
        else:
            self.tts_btn.configure(text="🔇", fg_color="#555555")

        voice_cfg = new_config.get("voice", {})
        self.voice.update_config(voice_cfg)

        # 重新绑定热键
        self._setup_hotkeys()

        self._add_message("✅ 设置已保存", is_user=False)

    # ══════════════════════════════════════════
    #  全局热键
    # ══════════════════════════════════════════

    def _setup_hotkeys(self):
        """注册全局热键"""
        try:
            import keyboard as kb

            # 清理旧钩子
            if hasattr(self, '_kb_hooks'):
                for hook in self._kb_hooks:
                    try:
                        kb.unhook(hook)
                    except Exception:
                        pass
            try:
                kb.unhook_all_hotkeys()
            except Exception:
                pass
            self._kb_hooks = []

            shortcuts = self.config.get("shortcuts", {})
            voice_key = shortcuts.get("voice_key", "ctrl+shift+v")
            toggle_key = shortcuts.get("toggle_window", "ctrl+shift+w")

            # 语音热键 — 按下开始录音，松开停止+识别
            voice_parts = voice_key.lower().replace(" ", "").split("+")
            self._voice_hotkey_pressed = set()

            def on_press(k):
                self._voice_hotkey_pressed.add(k.name if hasattr(k, 'name') else k)
                if self._match_hotkey(voice_parts, self._voice_hotkey_pressed):
                    if not self.is_recording and self.voice.is_ready:
                        self.after(0, self._start_recording)

            def on_release(k):
                released = k.name if hasattr(k, 'name') else k
                if released in self._voice_hotkey_pressed:
                    self._voice_hotkey_pressed.discard(released)
                if self.is_recording and not self._match_hotkey(
                        voice_parts, self._voice_hotkey_pressed):
                    self.after(0, self._stop_recording)

            hook1 = kb.on_press(on_press, suppress=False)
            hook2 = kb.on_release(on_release, suppress=False)
            self._kb_hooks = [hook1, hook2]

            # 窗口切换热键
            def on_toggle():
                self.after(0, self._toggle_window)
            try:
                kb.add_hotkey(toggle_key, on_toggle, suppress=False)
            except Exception as e:
                print(f"[Hotkey] 切换热键注册失败: {e}")

        except ImportError:
            print("[Hotkey] keyboard 库未安装，热键不可用")

    @staticmethod
    def _match_hotkey(parts: list, pressed: set) -> bool:
        """检查按下的按键是否匹配热键组合"""
        parts_set = set(p.replace(" ", "").lower() for p in parts)
        # 映射 keyboard 库按键名
        pressed_normalized = set()
        for k in pressed:
            k_lower = str(k).lower().replace(" ", "")
            # ctrl -> control
            if k_lower == "ctrl":
                k_lower = "control"
            pressed_normalized.add(k_lower)
        return parts_set.issubset(pressed_normalized) and len(pressed_normalized) >= len(parts_set)

    def _on_voice_hotkey(self):
        """语音热键回调"""
        self.after(0, self._toggle_voice)

    def _on_toggle_hotkey(self):
        """窗口切换热键回调"""
        self.after(0, self._toggle_window)

    def _toggle_window(self):
        """显示/隐藏窗口"""
        if self.state() == "iconic" or not self.winfo_viewable():
            self.deiconify()
            self.lift()
            self.focus_force()
        else:
            self.iconify()

    def _on_enter_key(self, event):
        """回车发送消息（Shift+Enter 换行）"""
        # 在 customtkinter 中，Return 默认插入换行
        # 判断是否按下 Shift
        if not event.state & 0x0001:  # 没有 Shift
            self._send_message()
            return "break"  # 阻止默认行为
        return None  # 允许 Shift+Enter 换行

    # ══════════════════════════════════════════
    #  系统托盘
    # ══════════════════════════════════════════

    def _setup_tray(self):
        """尝试设置系统托盘图标（可选）"""
        try:
            import pystray
            from pystray import MenuItem as Item
            icon_image = self._create_tray_icon()

            def on_show(icon, item):
                icon.stop()
                self.after(0, self._show_from_tray)

            def on_quit(icon, item):
                icon.stop()
                self.after(0, self._quit_app)

            menu = (
                Item("显示窗口", on_show, default=True),
                Item("退出", on_quit),
            )
            self.tray_icon = pystray.Icon("ai_voice_assistant", icon_image,
                                          "AI 语音助手", menu)
            self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
            self.tray_thread.start()
            print("[Tray] 系统托盘已启动")
        except ImportError:
            print("[Tray] pystray 未安装，系统托盘不可用")
        except Exception as e:
            print(f"[Tray] 系统托盘初始化失败: {e}")

    def _create_tray_icon(self):
        """创建系统托盘图标（16x16 蓝色麦克风图案）"""
        try:
            from PIL import ImageDraw
            size = 64
            img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # 绘制一个简单的麦克风图标
            cx, cy = size // 2, size // 2
            # 麦克风主体
            draw.rectangle([cx - 8, cy - 14, cx + 8, cy + 4],
                           fill=(79, 195, 247, 255),  # ACCENT_COLOR
                           outline=None)
            # 麦克风顶部弧
            draw.ellipse([cx - 8, cy - 18, cx + 8, cy - 6],
                         fill=(79, 195, 247, 255))
            # 底座
            draw.rectangle([cx - 10, cy + 4, cx + 10, cy + 8],
                           fill=(79, 195, 247, 255))
            # 支架
            draw.rectangle([cx - 2, cy + 8, cx + 2, cy + 16],
                           fill=(79, 195, 247, 255))
            # 底座横线
            draw.rectangle([cx - 12, cy + 16, cx + 12, cy + 20],
                           fill=(79, 195, 247, 255))
            return img
        except Exception:
            from PIL import Image
            return Image.new("RGBA", (64, 64), (79, 195, 247, 255))

    def _show_from_tray(self):
        """从托盘恢复窗口"""
        self.deiconify()
        self.lift()
        self.focus_force()

    # ══════════════════════════════════════════
    #  窗口事件
    # ══════════════════════════════════════════

    def _on_close(self):
        """关闭窗口事件 — 最小化到托盘或退出"""
        if self.tray_icon is not None:
            self.withdraw()
            if self.tray_icon and self.tray_thread and self.tray_thread.is_alive():
                self.tray_icon.notify("AI 语音助手已最小化到系统托盘", "AI 语音助手")
        else:
            self._quit_app()

    def _quit_app(self):
        """退出应用"""
        self.audio.cleanup()
        try:
            import keyboard as kb
            if hasattr(self, '_kb_hooks'):
                for hook in self._kb_hooks:
                    try:
                        kb.unhook(hook)
                    except Exception:
                        pass
            kb.unhook_all_hotkeys()
        except Exception:
            pass
        self.destroy()
        os._exit(0)


def run():
    """启动主窗口"""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    app = MainWindow()
    app.mainloop()
