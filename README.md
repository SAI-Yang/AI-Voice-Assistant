# AI 语音助手桌面版

基于 faster-whisper 离线语音识别 + 大语言模型对话的 Windows 桌面应用。

## 功能

- **语音输入**：按住热键说话，松开自动识别（faster-whisper base 模型，本地运行）
- **AI 对话**：支持 OpenAI 兼容 API（DeepSeek、通义千问、OpenAI 等），流式输出
- **语音播报**：AI 回复自动朗读（edge-tts 高音质，支持中英文）
- **对话管理**：多对话切换，历史保留
- **系统托盘**：最小化到托盘后台运行
- **全局热键**：自定义快捷键，全局可用

## 安装

### 1. 克隆或下载项目

```bash
cd ai-voice-assistant
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

> 某些系统可能需要额外安装 PortAudio（pyaudio 依赖）：
> - Windows：`pip install pyaudio` 通常可直接安装
> - Linux：`sudo apt install portaudio19-dev python3-pyaudio`
> - macOS：`brew install portaudio`

### 3. 运行

```bash
python run.py
# 或
python -m app.main
```

首次运行会自动下载 faster-whisper base 模型（约 140MB）。

## 使用

### 配置 API

1. 点击右上角 ⚙️ 设置按钮
2. 在 "API 配置" 标签页填入 API Base URL 和 API Key
3. 选择模型，点击保存

### 文字对话

在底部输入框输入文字，按 Enter 发送。Shift+Enter 换行。

### 语音输入

- **点击 🎤 按钮**：点击开始录音，再次点击停止并识别
- **全局热键**（默认 Ctrl+Shift+V）：按住说话，松开识别
- 识别结果自动填入输入框并发送

### 语音播报

- 点击 🔊 按钮切换 TTS 开关
- AI 回复会自动朗读

## 配置

配置文件位于 `config/config.json`：

```json
{
  "llm": {
    "api_base": "API 地址",
    "api_key": "API 密钥",
    "model": "模型名称",
    "temperature": 0.7,
    "system_prompt": "系统提示词"
  },
  "voice": {
    "model_size": "base",
    "language": "zh",
    "vad_threshold": 0.5
  },
  "tts": {
    "enabled": true,
    "voice": "zh-CN-XiaoxiaoNeural",
    "speed": 1.0
  },
  "shortcuts": {
    "voice_key": "ctrl+shift+v",
    "toggle_window": "ctrl+shift+w"
  }
}
```

也可以在设置界面中修改。

## 打包

```bash
python build.py
```

生成的可执行文件在 `dist/AI语音助手/` 目录下。

### 打包注意事项

- PyInstaller 打包时需确保 TCL/TK 库路径正确
- faster-whisper 模型首次运行时会下载到 `models/` 目录
- 如需离线使用，先运行一次应用让模型下载完成

## 技术栈

- **UI**: customtkinter
- **语音识别**: faster-whisper (base model)
- **大语言模型**: OpenAI 兼容 API
- **语音合成**: edge-tts / pyttsx3
- **音频处理**: pyaudio
- **全局热键**: keyboard

## 项目结构

```
ai-voice-assistant/
├── app/
│   ├── __init__.py
│   ├── main.py          # 应用入口
│   ├── ui_main.py       # 主界面
│   ├── ui_settings.py   # 设置对话框
│   ├── voice_engine.py  # 语音识别引擎
│   ├── llm_engine.py    # LLM 调用接口
│   ├── tts_engine.py    # 语音合成引擎
│   └── audio_handler.py # 音频录制与播放
├── config/
│   └── config.json      # 配置文件
├── models/              # 语音模型目录
├── requirements.txt     # Python 依赖
├── run.py               # 启动入口
└── build.py             # 打包脚本
```
