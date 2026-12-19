"""Short local microphone recordings. Never download weights during a request."""
import io
import logging
import shutil
import subprocess
import threading
import wave
import sys
from pathlib import Path

_packages = Path(__file__).resolve().parents[1] / "portal" / "asr_packages"
if _packages.is_dir():
    sys.path.append(str(_packages))

DEFAULT_PROMPT = "以下是普通话简体中文语音，涉及武汉汉口老街、巴公房子、平和打包厂、江汉关、陶仙居热干面。"


def simplified(text: str) -> str:
    if sys.platform == "win32" and text:
        import ctypes
        buf = ctypes.create_unicode_buffer(len(text) * 2 + 1)
        # Windows Chinese (PRC), LCMAP_SIMPLIFIED_CHINESE.
        if ctypes.windll.kernel32.LCMapStringW(0x0804, 0x02000000, text, -1, buf, len(buf)):
            return buf.value.replace("麽", "么")
    return text.translate(str.maketrans("漢麼樣嗎廠舊島長樓關邊裡這個築歷區鄰誰時間", "汉么样吗厂旧岛长楼关边里这个筑历区邻谁时间"))


_lock = threading.Lock()
_model = None


def _recognize(pcm, prompt):
    global _model
    import numpy as np
    from faster_whisper import WhisperModel
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
    with _lock:
        if _model is None:
            _model = WhisperModel("base", device="cpu", compute_type="int8",
                                  local_files_only=True)
        segments, _ = _model.transcribe(samples, language="zh",
                                        initial_prompt=prompt or DEFAULT_PROMPT, vad_filter=True)
        return "".join(s.text for s in segments).strip()


def transcribe_audio_bytes(data: bytes, filename: str, prompt: str = "") -> dict:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"ok": False, "error": "未找到 ffmpeg"}
    try:
        pcm = subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
             "-i", "pipe:0", "-vn", "-ac", "1", "-ar", "16000", "-t", "61",
             "-f", "s16le", "pipe:1"], input=data, capture_output=True,
            timeout=20, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        ).stdout
        if not pcm or len(pcm) > 60 * 32000:
            raise ValueError
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"ok": False, "error": "请上传不超过 60 秒的有效音频"}
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", ""))
        out.writeframes(pcm)
    wav = buf.getvalue()
    try:
        return {"ok": True, "engine": "faster-whisper-base", "text": simplified(_recognize(pcm, prompt))}
    except Exception:
        logging.exception("Local speech recognition unavailable")
        from shared.openai_media_client import get_openai_config, transcribe_stt_openai
        if get_openai_config()["api_key"]:
            return dict(transcribe_stt_openai(wav, filename="audio.wav"), engine="openai")
        return {"ok": False, "error": "本地语音识别不可用，请检查 faster-whisper 和 base 模型"}


