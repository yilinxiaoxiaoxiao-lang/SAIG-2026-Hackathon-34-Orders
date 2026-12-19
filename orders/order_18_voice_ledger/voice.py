"""Short Chinese ledger recordings. No application-level audio storage."""
import base64
import io
import logging
import re
import shutil
import subprocess
import wave
from pathlib import Path
from threading import Lock

import httpx
from fastapi import HTTPException, UploadFile

try:
    from shared import openai_media_client as media
except ImportError:
    media = None

PROMPT = "陶仙居热干面、鱼籽炸酱面、牛肉面、碱面、芝麻酱、葱花、豆皮、面窝、卖了、进了、花了、块钱、斤"
LIMIT = 16 * 1024 * 1024
RATE = 16000
model = None
lock = Lock()
log = logging.getLogger("uvicorn.error")


def decode(file):
    if Path(file.filename or "").suffix.lower() not in {".webm", ".ogg", ".wav", ".mp3", ".m4a"}:
        raise HTTPException(415, "请上传 WebM、OGG、WAV、MP3 或 M4A 音频。")
    if file.size and file.size > LIMIT:
        raise HTTPException(413, "录音不能超过 16 MB。")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise HTTPException(503, "未找到 FFmpeg，请检查服务环境。")
    try:
        result = subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
             "-format_whitelist", "matroska,webm,ogg,wav,mp3,mov,mp4,m4a,3gp,3g2,mj2",
             "-i", "pipe:0", "-map", "0:a:0", "-t", "61", "-ac", "1", "-ar", str(RATE),
             "-f", "wav", "-c:a", "pcm_s16le", "pipe:1"],
            input=file.file.read(LIMIT + 1), capture_output=True, timeout=15, check=True)
        with wave.open(io.BytesIO(result.stdout)) as wav:
            pcm = wav.readframes(61 * RATE)
    except (subprocess.SubprocessError, wave.Error, EOFError, OSError):
        raise HTTPException(422, "无法读取录音，请检查音频格式或重新录制。")
    if len(pcm) > RATE * 120:
        raise HTTPException(422, "请将录音控制在 60 秒以内。")
    if len(pcm) < RATE // 2 or not any(pcm):
        raise HTTPException(422, "录音过短或没有声音，请重试。")
    return pcm


def local(pcm):
    global model
    import numpy as np
    from faster_whisper import WhisperModel
    with lock:
        if model is None:
            log.info("Loading local Whisper base")
            model = WhisperModel("base", device="cpu", compute_type="int8", local_files_only=True)
        audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        segments, _ = model.transcribe(audio, language="zh", initial_prompt=PROMPT,
                                       temperature=0, condition_on_previous_text=False)
        return "".join(s.text for s in segments).strip()


def providers():
    if not media:
        return []
    active = media.get_active_media_provider()
    configs = {"openai": media.get_openai_config(), "bailian": media.get_bailian_config()}
    return [(k, configs[k]) for k in sorted(configs, key=lambda k: k != active) if configs[k]["api_key"]]


def cloud(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", ""))
        wav.writeframes(pcm)
    for name, cfg in providers():
        try:
            if name == "openai":
                transcribe = getattr(media, "transcribe_audio_openai", None) or media.transcribe_stt_openai
                data = transcribe(buf.getvalue(), language="zh")
                if data["ok"]:
                    return data["text"].strip(), "openai-" + data["model"]
            else:
                model_id = cfg["stt_model"]
                if model_id == "qwen-audio-asr":
                    model_id = "qwen3-asr-flash"
                audio = "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode()
                part = {"type": "input_audio", "input_audio": {"data": audio}}
                response = httpx.post(cfg["base_url"] + "/chat/completions", timeout=35,
                    headers={"Authorization": "Bearer " + cfg["api_key"]},
                    json={"model": model_id, "messages": [{"role": "user", "content": [part]}],
                          "asr_options": {"language": "zh"}})
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"].strip(), "bailian-" + model_id
        except Exception as exc:
            log.warning("%s unavailable (%s)", name, type(exc).__name__)
    raise HTTPException(503, "转写引擎不可用，请检查本地模型或改用文字。")


def transcribe(file: UploadFile):
    pcm = decode(file)
    try:
        text, engine = local(pcm), "faster-whisper-base"
    except Exception as exc:
        log.warning("Local ASR unavailable (%s)", type(exc).__name__)
        text, engine = cloud(pcm)
    if not text or text == PROMPT:
        raise HTTPException(422, "没有听清，请靠近麦克风重试。")
    # Correct homophones only in a unit-price phrase. Never alter numbers.
    text = re.sub(r"[煤没梅](?=(?:碗|斤|份|杯|个|瓶)[零一二两三四五六七八九十百千\d.点]+[块元])", "每", text)
    return dict(ok=True, text=text, engine=engine, duration_sec=round(len(pcm)/(2*RATE), 2))
