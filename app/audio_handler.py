"""音频录制与播放处理"""

import pyaudio
import wave
import numpy as np
import threading
import time
import os
import tempfile
from pathlib import Path


class AudioHandler:
    """音频录制与播放

    提供麦克风录音、音频播放、临时文件管理功能。
    录制参数: 16kHz, mono, 16-bit PCM。
    """

    SAMPLE_RATE = 16000
    CHANNELS = 1
    SAMPLE_WIDTH = 2  # 16-bit
    CHUNK_SIZE = 1024
    FORMAT = pyaudio.paInt16

    def __init__(self):
        self.p = pyaudio.PyAudio()
        self.recording = False
        self.audio_frames = []
        self._record_thread = None
        self._record_stream = None

    # ── 录音 ──

    def start_recording(self):
        """开始录音，异步采集音频块"""
        if self.recording:
            return
        self.recording = True
        self.audio_frames = []
        self._record_thread = threading.Thread(target=self._record_loop, daemon=True)
        self._record_thread.start()

    def _record_loop(self):
        try:
            self._record_stream = self.p.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.SAMPLE_RATE,
                input=True,
                frames_per_buffer=self.CHUNK_SIZE,
                stream_callback=self._record_callback,
            )
            # 保持流打开直到停止
            while self.recording:
                time.sleep(0.05)
        except Exception as e:
            print(f"[Audio] 录音启动失败: {e}")
            self.recording = False

    def _record_callback(self, in_data, frame_count, time_info, status):
        if self.recording:
            self.audio_frames.append(in_data)
        return (None, pyaudio.paContinue)

    def stop_recording(self) -> np.ndarray:
        """停止录音，返回 float32 音频数据 (范围 [-1, 1])"""
        if not self.recording:
            return np.array([], dtype=np.float32)
        self.recording = False
        if self._record_thread:
            self._record_thread.join(timeout=3.0)
        if self._record_stream:
            try:
                self._record_stream.stop_stream()
                self._record_stream.close()
            except Exception:
                pass
            self._record_stream = None
        if not self.audio_frames:
            return np.array([], dtype=np.float32)
        raw = b''.join(self.audio_frames)
        audio_int16 = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
        return audio_int16 / 32768.0

    # ── 播放 ──

    def play_audio(self, audio_data: np.ndarray, rate: int = 24000):
        """播放 float32 音频数据，异步不阻塞"""
        def _play():
            try:
                stream = self.p.open(
                    format=pyaudio.paFloat32,
                    channels=1,
                    rate=rate,
                    output=True,
                )
                chunk_size = 4096
                data = audio_data.astype(np.float32).tobytes()
                offset = 0
                while offset < len(data):
                    chunk = data[offset:offset + chunk_size * 4]
                    if not chunk:
                        break
                    stream.write(chunk)
                    offset += len(chunk)
                stream.close()
            except Exception as e:
                print(f"[Audio] 播放失败: {e}")
        threading.Thread(target=_play, daemon=True).start()

    def play_wav(self, wav_path: str):
        """播放 WAV 文件"""
        def _play():
            try:
                wf = wave.open(wav_path, 'rb')
                stream = self.p.open(
                    format=self.p.get_format_from_width(wf.getsampwidth()),
                    channels=wf.getnchannels(),
                    rate=wf.getframerate(),
                    output=True,
                )
                data = wf.readframes(wf.getnframes())
                stream.write(data)
                stream.close()
                wf.close()
            except Exception as e:
                print(f"[Audio] WAV 播放失败: {e}")
        threading.Thread(target=_play, daemon=True).start()

    # ── 文件管理 ──

    def save_recording(self, audio_data: np.ndarray, path: str = None) -> str:
        """将录音数据保存为 WAV 文件，返回路径"""
        if path is None:
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            path = tmp.name
            tmp.close()
        audio_int16 = (audio_data * 32767).clip(-32768, 32767).astype(np.int16)
        with wave.open(path, 'wb') as wf:
            wf.setnchannels(self.CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(self.SAMPLE_RATE)
            wf.writeframes(audio_int16.tobytes())
        return path

    @staticmethod
    def get_duration(audio_data: np.ndarray, sample_rate: int = SAMPLE_RATE) -> float:
        """获取音频时长（秒）"""
        return len(audio_data) / sample_rate

    # ── 资源清理 ──

    def cleanup(self):
        """释放 PyAudio 资源"""
        self.recording = False
        try:
            self.p.terminate()
        except Exception:
            pass
