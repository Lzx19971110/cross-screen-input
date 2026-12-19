"""独立的 DeepSeek 语音转文字封装（从 freefall 抽出来，无外部项目依赖）。"""
from __future__ import annotations

import io
import time
import wave

import httpx


class AudioTooLong(RuntimeError):
    """音频超过接口单次上限，未发送。"""

    def __init__(self, vendor_label: str, seconds: float, limit_s: float):
        super().__init__(
            f"{vendor_label} speech-to-text takes at most {limit_s:.0f} s at a time; "
            f"this was {seconds:.0f} s, so nothing was sent"
        )
        self.vendor_label, self.seconds, self.limit_s = vendor_label, seconds, limit_s


def pcm_to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


class DeepSeekTranscription:
    """DeepSeek ASR 接口；自动识别语言。"""

    MAX_SECONDS = 120.0  # DeepSeek 单次请求音频上限

    def __init__(self, api_key: str | None, base_url: str):
        self.name = "deepseek:asr"
        self._key = api_key
        self.base_url = base_url
        self.last_ms = 0.0

    @property
    def key_missing(self) -> bool:
        return not self._key

    async def transcribe(self, pcm: bytes, rate: int) -> str:
        if self.key_missing:
            raise RuntimeError("no API key for STT deepseek:asr")
        seconds = len(pcm) / (2 * rate) if rate > 0 else 0.0
        if seconds > self.MAX_SECONDS:
            raise AudioTooLong("DeepSeek", seconds, self.MAX_SECONDS)
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
                resp = await client.post(
                    f"{self.base_url}/v1/tools/asr",
                    headers={"authorization": f"Bearer {self._key}"},
                    files={"file": ("audio.wav", pcm_to_wav(pcm, rate), "audio/wav")},
                )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"STT 网络错误: {exc}") from exc
        self.last_ms = (time.perf_counter() - t0) * 1000
        if resp.status_code >= 400:
            raise RuntimeError(f"STT HTTP {resp.status_code}: {resp.text[:200]}")
        return (resp.json().get("text") or "").strip()
