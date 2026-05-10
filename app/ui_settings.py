"""设置对话框 — API 配置、模型选择、语音与快捷键设置"""

import json
import os
import customtkinter as ctk
from tkinter import messagebox
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.json"

# 常用模型预设
MODEL_PRESETS = {
    "DeepSeek": [
        "deepseek-chat",
        "deepseek-reasoner",
    ],
    "OpenAI": [
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-4-turbo",
        "gpt-3.5-turbo",
    ],
    "通义千问": [
        "qwen-plus",
        "qwen-turbo",
        "qwen-max",
    ],
    "月之暗面": [
        "moonshot-v1-8k",
        "moonshot-v1-32k",
        "moonshot-v1-128k",
    ],
    "GLM": [
        "glm-4-plus",
        "glm-4-air",
    ],
}

# 语音识别语言选项
LANGUAGE_OPTIONS = [
    ("中文", "zh"),
    ("英文", "en"),
    ("日语", "ja"),
    ("自动检测", None),
]

# TTS 语音选项
TTS_VOICE_OPTIONS = [
    "zh-CN-XiaoxiaoNeural",
    "zh-CN-XiaoyiNeural",
    "zh-CN-YunjianNeural",
    "zh-CN-YunxiNeural",
    "zh-CN-YunyangNeural",
    "zh-HK-HiuGaaiNeural",
    "zh-TW-HsiaoChenNeural",
    "en-US-JennyNeural",
    "en-US-GuyNeural",
    "ja-JP-NanamiNeural",
]


def load_config() -> dict:
    """加载配置文件"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_config(config: dict):
    """保存配置文件"""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


class SettingsDialog(ctk.CTkToplevel):
    """设置对话框"""

    def __init__(self, parent, config: dict, on_save: callable = None):
        super().__init__(parent)
        self.config = config
        self.on_save = on_save
        self.result = None

        self.title("设置")
        self.geometry("600x520")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # 置中
        self.update_idletasks()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        px = parent.winfo_x()
        py = parent.winfo_y()
        x = px + (pw - 600) // 2
        y = py + (ph - 520) // 2
        self.geometry(f"+{x}+{y}")

        self._build_ui()
        self._load_values()

    def _build_ui(self):
        """构建界面"""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Tab 视图
        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=0, column=0, padx=10, pady=(10, 0), sticky="nsew")

        # ── LLM 设置 ──
        tab_llm = self.tabview.add("API 配置")
        tab_llm.grid_columnconfigure(1, weight=1)

        row = 0
        ctk.CTkLabel(tab_llm, text="API Base URL", anchor="w").grid(
            row=row, column=0, padx=10, pady=(15, 5), sticky="w")
        self.api_base_entry = ctk.CTkEntry(tab_llm, placeholder_text="https://api.deepseek.com")
        self.api_base_entry.grid(row=row, column=1, padx=10, pady=(15, 5), sticky="ew")
        row += 1

        ctk.CTkLabel(tab_llm, text="API Key", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.api_key_entry = ctk.CTkEntry(tab_llm, placeholder_text="sk-...", show="*")
        self.api_key_entry.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        row += 1

        ctk.CTkLabel(tab_llm, text="模型", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        model_frame = ctk.CTkFrame(tab_llm, fg_color="transparent")
        model_frame.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        model_frame.grid_columnconfigure(0, weight=1)

        self.model_combo = ctk.CTkComboBox(
            model_frame, values=["deepseek-chat", "deepseek-reasoner", "gpt-4o-mini"],
            state="normal")
        self.model_combo.grid(row=0, column=0, sticky="ew")
        self.model_combo.bind("<Button-1>", self._on_model_dropdown)
        row += 1

        ctk.CTkLabel(tab_llm, text="Temperature", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.temp_slider = ctk.CTkSlider(tab_llm, from_=0, to=2, number_of_steps=20)
        self.temp_slider.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        self.temp_label = ctk.CTkLabel(tab_llm, text="0.7", width=40)
        self.temp_label.grid(row=row, column=2, padx=(0, 10), pady=5)
        self.temp_slider.configure(command=lambda v: self.temp_label.configure(text=f"{v:.1f}"))
        row += 1

        ctk.CTkLabel(tab_llm, text="系统提示词", anchor="w").grid(
            row=row, column=0, padx=10, pady=(15, 5), sticky="w")
        self.system_prompt_text = ctk.CTkTextbox(tab_llm, height=100)
        self.system_prompt_text.grid(
            row=row, column=0, columnspan=3, padx=10, pady=(15, 10), sticky="ew")
        row += 1

        # ── 语音设置 ──
        tab_voice = self.tabview.add("语音")
        tab_voice.grid_columnconfigure(1, weight=1)

        row = 0
        ctk.CTkLabel(tab_voice, text="模型尺寸", anchor="w").grid(
            row=row, column=0, padx=10, pady=(15, 5), sticky="w")
        self.model_size_combo = ctk.CTkComboBox(
            tab_voice, values=["tiny", "base", "small", "medium"],
            state="readonly")
        self.model_size_combo.grid(row=row, column=1, padx=10, pady=(15, 5), sticky="ew")
        row += 1

        ctk.CTkLabel(tab_voice, text="识别语言", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.lang_combo = ctk.CTkComboBox(
            tab_voice, values=[l[0] for l in LANGUAGE_OPTIONS],
            state="readonly")
        self.lang_combo.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        row += 1

        ctk.CTkLabel(tab_voice, text="VAD 阈值", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.vad_slider = ctk.CTkSlider(tab_voice, from_=0, to=1, number_of_steps=20)
        self.vad_slider.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        self.vad_label = ctk.CTkLabel(tab_voice, text="0.5", width=40)
        self.vad_label.grid(row=row, column=2, padx=(0, 10), pady=5)
        self.vad_slider.configure(command=lambda v: self.vad_label.configure(text=f"{v:.1f}"))
        row += 1

        # ── TTS 设置 ──
        tab_tts = self.tabview.add("语音播报")
        tab_tts.grid_columnconfigure(1, weight=1)

        row = 0
        self.tts_enable_var = ctk.BooleanVar(value=True)
        self.tts_enable_check = ctk.CTkCheckBox(
            tab_tts, text="启用语音播报", variable=self.tts_enable_var)
        self.tts_enable_check.grid(row=row, column=0, columnspan=2, padx=10, pady=(15, 5), sticky="w")
        row += 1

        ctk.CTkLabel(tab_tts, text="语音", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.tts_voice_combo = ctk.CTkComboBox(
            tab_tts, values=TTS_VOICE_OPTIONS, state="readonly")
        self.tts_voice_combo.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        row += 1

        ctk.CTkLabel(tab_tts, text="语速", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.tts_speed_slider = ctk.CTkSlider(tab_tts, from_=0.5, to=2.0, number_of_steps=15)
        self.tts_speed_slider.grid(row=row, column=1, padx=10, pady=5, sticky="ew")
        self.tts_speed_label = ctk.CTkLabel(tab_tts, text="1.0x", width=40)
        self.tts_speed_label.grid(row=row, column=2, padx=(0, 10), pady=5)
        self.tts_speed_slider.configure(command=lambda v: self.tts_speed_label.configure(text=f"{v:.1f}x"))

        # ── 快捷键 ──
        tab_shortcuts = self.tabview.add("快捷键")
        tab_shortcuts.grid_columnconfigure(1, weight=1)

        row = 0
        ctk.CTkLabel(tab_shortcuts, text="语音输入", anchor="w").grid(
            row=row, column=0, padx=10, pady=(15, 5), sticky="w")
        self.shortcut_voice_entry = ctk.CTkEntry(
            tab_shortcuts, placeholder_text="ctrl+shift+v")
        self.shortcut_voice_entry.grid(row=row, column=1, padx=10, pady=(15, 5), sticky="ew")
        row += 1

        ctk.CTkLabel(tab_shortcuts, text="显示/隐藏窗口", anchor="w").grid(
            row=row, column=0, padx=10, pady=5, sticky="w")
        self.shortcut_toggle_entry = ctk.CTkEntry(
            tab_shortcuts, placeholder_text="ctrl+shift+w")
        self.shortcut_toggle_entry.grid(row=row, column=1, padx=10, pady=5, sticky="ew")

        # ── 底部按钮 ──
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=1, column=0, padx=10, pady=10, sticky="ew")
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_frame, text="取消",
            command=self.destroy,
        ).grid(row=0, column=0, padx=5, sticky="ew")

        ctk.CTkButton(
            btn_frame, text="保存",
            command=self._on_save,
        ).grid(row=0, column=1, padx=5, sticky="ew")

    def _on_model_dropdown(self, event=None):
        """展开模型下拉时动态更新预设列表"""
        current = self.model_combo.get()
        all_models = [current] if current else []
        seen = {current}
        for provider, models in MODEL_PRESETS.items():
            for m in models:
                if m not in seen:
                    all_models.append(m)
                    seen.add(m)
        self.model_combo.configure(values=all_models)

    def _load_values(self):
        """从配置加载值到控件"""
        llm = self.config.get("llm", {})
        voice = self.config.get("voice", {})
        tts = self.config.get("tts", {})
        shortcuts = self.config.get("shortcuts", {})

        self.api_base_entry.insert(0, llm.get("api_base", ""))
        self.api_key_entry.insert(0, llm.get("api_key", ""))

        model = llm.get("model", "deepseek-chat")
        self.model_combo.set(model)
        self._on_model_dropdown()
        self.model_combo.set(model)

        temp = llm.get("temperature", 0.7)
        self.temp_slider.set(temp)
        self.temp_label.configure(text=f"{temp:.1f}")

        system_text = llm.get("system_prompt", "你是一个有用的AI助手。")
        self.system_prompt_text.delete("0.0", "end")
        self.system_prompt_text.insert("0.0", system_text)

        self.model_size_combo.set(voice.get("model_size", "base"))
        lang = voice.get("language", "zh")
        for name, code in LANGUAGE_OPTIONS:
            if code == lang:
                self.lang_combo.set(name)
                break
        else:
            self.lang_combo.set("中文")

        vad = voice.get("vad_threshold", 0.5)
        self.vad_slider.set(vad)
        self.vad_label.configure(text=f"{vad:.1f}")

        self.tts_enable_var.set(tts.get("enabled", True))
        self.tts_voice_combo.set(tts.get("voice", "zh-CN-XiaoxiaoNeural"))
        speed = tts.get("speed", 1.0)
        self.tts_speed_slider.set(speed)
        self.tts_speed_label.configure(text=f"{speed:.1f}x")

        self.shortcut_voice_entry.insert(0, shortcuts.get("voice_key", ""))
        self.shortcut_toggle_entry.insert(0, shortcuts.get("toggle_window", ""))

    def _collect_values(self) -> dict:
        """从控件收集值到配置字典"""
        # 语言代码映射
        lang_map = dict(LANGUAGE_OPTIONS)
        lang_name = self.lang_combo.get()
        lang_code = None
        for name, code in LANGUAGE_OPTIONS:
            if name == lang_name:
                lang_code = code
                break

        return {
            "llm": {
                "api_base": self.api_base_entry.get().strip(),
                "api_key": self.api_key_entry.get().strip(),
                "model": self.model_combo.get().strip(),
                "temperature": round(self.temp_slider.get(), 1),
                "system_prompt": self.system_prompt_text.get("0.0", "end").strip(),
            },
            "voice": {
                "model_size": self.model_size_combo.get(),
                "language": lang_code or "zh",
                "vad_threshold": round(self.vad_slider.get(), 1),
            },
            "tts": {
                "enabled": bool(self.tts_enable_var.get()),
                "voice": self.tts_voice_combo.get(),
                "speed": round(self.tts_speed_slider.get(), 1),
            },
            "shortcuts": {
                "voice_key": self.shortcut_voice_entry.get().strip(),
                "toggle_window": self.shortcut_toggle_entry.get().strip(),
            },
        }

    def _on_save(self):
        """保存设置"""
        new_config = self._collect_values()
        save_config(new_config)
        self.result = new_config
        if self.on_save:
            self.on_save(new_config)
        self.destroy()
