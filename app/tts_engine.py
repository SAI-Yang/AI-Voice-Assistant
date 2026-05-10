"""文字转语音引擎 — 支持 edge-tts 和 pyttsx3 双引擎"""

import asyncio
import os
import sys
import threading
import tempfile
from pathlib import Path


class TTSEngine:
    """文字转语音引擎

    主引擎: edge-tts（联网，高音质，中文效果好）
    备选:   pyttsx3（离线，低音质）
    异步播放，不阻塞 UI。
    """

    def __init__(self, config: dict):
        self.enabled = config.get("enabled", True)
        self.voice = config.get("voice", "zh-CN-XiaoxiaoNeural")
        self.speed = config.get("speed", 1.0)
        self._edge_available = False
        self._pyttsx3_available = False
        self._check_engines()

    def _check_engines(self):
        """检测可用引擎"""
        try:
            import edge_tts
            self._edge_available = True
        except ImportError:
            pass
        try:
            import pyttsx3
            # 快速验证引擎可用性
            try:
                engine = pyttsx3.init()
                engine.stop()
            except Exception:
                pass
            self._pyttsx3_available = True
        except ImportError:
            pass

    def update_config(self, config: dict):
        self.enabled = config.get("enabled", self.enabled)
        self.voice = config.get("voice", self.voice)
        self.speed = config.get("speed", self.speed)

    def speak(self, text: str):
        """异步播报文字

        不阻塞调用线程，引擎在后台线程中完成播放。
        """
        if not self.enabled or not text:
            return
        threading.Thread(target=self._speak_sync, args=(text,), daemon=True).start()

    def _speak_sync(self, text: str):
        """同步播报（在后台线程执行）"""
        try:
            if self._edge_available:
                asyncio.run(self._speak_edge(text))
            elif self._pyttsx3_available:
                self._speak_pyttsx3(text)
        except Exception as e:
            print(f"[TTS] 播报失败: {e}", file=sys.stderr)

    async def _speak_edge(self, text: str):
        """使用 edge-tts 播报"""
        import edge_tts

        rate_str = "+0%"
        if self.speed > 1.2:
            rate_str = f"+{int((self.speed - 1) * 100)}%"
        elif self.speed < 0.8:
            rate_str = f"-{int((1 - self.speed) * 100)}%"

        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice,
            rate=rate_str,
        )

        # 保存到临时文件
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp_path = tmp.name
        tmp.close()

        try:
            await communicate.save(tmp_path)
            # 播放
            self._play_audio_file(tmp_path)
        except Exception as e:
            print(f"[TTS] edge-tts 错误: {e}", file=sys.stderr)
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    def _speak_pyttsx3(self, text: str):
        """使用 pyttsx3 播报（离线备选）"""
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty("rate", int(150 * self.speed))
        engine.setProperty("volume", 0.8)
        engine.say(text)
        engine.runAndWait()

    # ── 播放器 ──

    def _play_audio_file(self, path: str):
        """播放音频文件，尝试多种方法"""
        try:
            # 方法1: 用 pyaudio 播放（只支持 WAV，MP3 需转换）
            if path.endswith(".mp3"):
                # 尝试用系统默认播放器
                self._play_system_default(path)
            else:
                import wave
                import pyaudio
                wf = wave.open(path, "rb")
                p = pyaudio.PyAudio()
                stream = p.open(
                    format=p.get_format_from_width(wf.getsampwidth()),
                    channels=wf.getnchannels(),
                    rate=wf.getframerate(),
                    output=True,
                )
                data = wf.readframes(wf.getnframes())
                stream.write(data)
                stream.close()
                p.terminate()
                wf.close()
                # 删除临时文件
                try:
                    os.unlink(path)
                except Exception:
                    pass
        except Exception as e:
            print(f"[TTS] 播放失败，改用系统默认: {e}", file=sys.stderr)
            self._play_system_default(path)

    def _play_system_default(self, path: str):
        """用系统默认程序播放音频"""
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                os.system(f"afplay '{path}' &")
            else:
                os.system(f"aplay '{path}' &")
        except Exception as e:
            print(f"[TTS] 系统播放失败: {e}", file=sys.stderr)

    def stop(self):
        """停止当前播报（pyttsx3 不支持中断）"""
        pass
