"""录音、断句、转写公共函数：默认麦克风 -> VAD 断句 -> DeepSeek ASR 转文字。"""
from __future__ import annotations

import os
import queue
import time
from pathlib import Path

import sounddevice as sd

from local_stt import DeepSeekTranscription
from local_vad import EnergyVAD

RATE = 16000


def _api_key() -> str:
    """DeepSeek API Key：优先环境变量 DEEPSEEK_API_KEY，其次同目录 deepseek_key.txt。"""
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    key_file = Path(__file__).with_name("deepseek_key.txt")
    if key_file.exists():
        key = key_file.read_text(encoding="utf-8").strip()
        if key:
            return key
    raise RuntimeError(
        "缺少 DeepSeek API Key：请设置环境变量 DEEPSEEK_API_KEY，"
        "或在本目录创建 deepseek_key.txt 并写入你的 Key"
    )


def _record(timeout_s: float) -> bytes | None:
    """阻塞录音，等到一句完整的语音或超时。返回 16k PCM16。"""
    q: queue.Queue[bytes] = queue.Queue()

    def callback(indata, frames, t, status):
        q.put(bytes(indata))

    # DeepSeek ASR 单次最多 120 秒，VAD 上限留到 110 秒，避免默认 20 秒把长句截断
    vad = EnergyVAD(rate=RATE, hangover_ms=1500, max_utterance_s=110.0)
    deadline = time.monotonic() + timeout_s
    with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=800, callback=callback):
        while time.monotonic() < deadline:
            try:
                chunk = q.get(timeout=max(0.05, min(0.2, deadline - time.monotonic())))
            except queue.Empty:
                continue
            for event in vad.feed(chunk, emit_speech=False):
                if event.kind == "start":
                    deadline = max(deadline, time.monotonic() + 116.0)  # 开口后不再被待命超时打断
                if event.kind == "end":
                    return event.pcm
    return None
