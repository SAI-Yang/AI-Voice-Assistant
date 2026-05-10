"""语音识别引擎 — 基于 faster-whisper"""

import os
import sys
import numpy as np
import threading
from pathlib import Path

# 模型下载镜像（国内加速）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


class VoiceEngine:
    """语音识别引擎

    使用 faster-whisper base 模型实现本地离线语音识别。
    支持 VAD（语音活动检测）自动过滤静音段。
    模型约 140MB，首次使用自动下载。
    """

    def __init__(self, model_size: str = "base", language: str = "zh",
                 vad_threshold: float = 0.5):
        self.model_size = model_size
        self.language = language
        self.vad_threshold = vad_threshold
        self.model = None
        self.ready_event = threading.Event()
        self._error = None

        # 后台加载模型
        self._load_thread = threading.Thread(target=self._load_model, daemon=True)
        self._load_thread.start()

    def _load_model(self):
        """后台加载 faster-whisper 模型"""
        try:
            import ssl
            ssl._create_default_https_context = ssl._create_unverified_context
            from faster_whisper import WhisperModel

            model_dir = str(Path(__file__).parent.parent / "models")
            os.makedirs(model_dir, exist_ok=True)

            self.model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type="int8",
                download_root=model_dir,
                cpu_threads=4,
                num_workers=1,
            )
            print(f"[Voice] 模型加载完成: {self.model_size}")
        except Exception as e:
            self._error = str(e)
            print(f"[Voice] 模型加载失败: {e}", file=sys.stderr)
        finally:
            self.ready_event.set()

    def wait_ready(self, timeout: float = 120) -> bool:
        """等待模型加载完成，返回是否就绪"""
        return self.ready_event.wait(timeout)

    @property
    def is_ready(self) -> bool:
        return self.ready_event.is_set() and self.model is not None

    @property
    def error(self) -> str:
        return self._error or ""

    def transcribe(self, audio_data: np.ndarray) -> str:
        """将音频数据转换为文字

        Args:
            audio_data: float32 音频数据，范围 [-1, 1]

        Returns:
            识别出的文字，失败返回空字符串
        """
        if self.model is None:
            return ""
        if len(audio_data) == 0:
            return ""
        if np.max(np.abs(audio_data)) < 0.001:
            return ""

        try:
            segments, info = self.model.transcribe(
                audio_data,
                language=self.language if self.language else None,
                beam_size=5,
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                    threshold=self.vad_threshold,
                ),
            )
            text = " ".join(s.text for s in segments).strip()
            return text
        except Exception as e:
            print(f"[Voice] 识别错误: {e}", file=sys.stderr)
            return ""

    def update_config(self, config: dict):
        """更新配置（部分参数需重启生效）"""
        self.language = config.get("language", self.language)
        self.vad_threshold = config.get("vad_threshold", self.vad_threshold)
        new_size = config.get("model_size", self.model_size)
        # 模型尺寸变更需要重新加载
        if new_size != self.model_size:
            self.model_size = new_size
            self.model = None
            self.ready_event.clear()
            threading.Thread(target=self._load_model, daemon=True).start()
