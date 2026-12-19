import os
from hashlib import sha256
from threading import Lock
from fastapi.responses import Response
from pydantic import BaseModel
from core.state import DATA, require, clean
from core import db
from core.diary_studio import books

cache = DATA / "tts_cache"
mutex = Lock()
model, voice = "qwen3-tts-flash", "Cherry"


class Reading(BaseModel):
    diary_id: str


def audio_type(data):
    if len(data) > 1024:
        if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
            return "audio/wav"
        if data.startswith(b"ID3") or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
            return "audio/mpeg"


def read(d: Reading):
    require(d.diary_id in books, "请重新生成日记", 404)
    text = books[d.diary_id]["body"]
    return synthesize(text, voice)


from typing import Literal
from pydantic import Field
from core.state import Input


class Speech(Input):
    cache_only: bool = False
    text: str = Field(min_length=1,max_length=600)
    voice: Literal["Cherry","Serena","Ethan"] = "Cherry"


def speak(d: Speech):
    from core.privacy_guard import redact
    require(redact(d.text)==d.text,"请移除个人信息")
    return synthesize(d.text,d.voice,d.cache_only)


def synthesize(text,voice,cache_only=False):
    require(clean(text), "请移除个人信息")
    key = sha256(f"{model}|{voice}|{text}".encode()).hexdigest()
    path = cache / (key + ".audio")
    if cache_only:
        data = path.read_bytes() if path.is_file() else b""
        require(audio_type(data), "预录语音不存在", 404)
        return Response(data, media_type=audio_type(data), headers={
            "X-TTS-Cache": "HIT", "X-TTS-Model": model, "X-TTS-Voice": voice})
    with mutex:
        try:
            data = path.read_bytes() if path.exists() else b""
            hit = bool(audio_type(data))
            if not hit:
                from shared.openai_media_client import generate_tts_bailian
                cache.mkdir(exist_ok=True)
                temp = path.with_suffix(f".{os.getpid()}.part")
                try:
                    result = generate_tts_bailian(text, model=model, voice=voice, out_path=temp)
                    if not result["ok"] or not audio_type(temp.read_bytes()):
                        raise ValueError("invalid audio")
                    temp.replace(path)
                    data = path.read_bytes()
                    db.register_asset(
                        path,
                        category="tts_audio",
                        mime_override=audio_type(data),
                        meta={"model": model, "voice": voice},
                    )
                finally:
                    temp.unlink(missing_ok=True)
            return Response(data, media_type=audio_type(data), headers={
                "X-TTS-Cache": "HIT" if hit else "MISS", "X-TTS-Model": model, "X-TTS-Voice": voice})
        except Exception:
            require(False, "百炼朗读暂不可用，请检查总控台配置和网络。日记仍可下载。", 503)
