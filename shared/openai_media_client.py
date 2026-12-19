"""Unified Media API Client (Alibaba Bailian / DashScope + OpenAI) with live .env hot-reload for SAIG."""

from __future__ import annotations

import base64
import os
import time
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
GENERATED_DIR = ROOT_DIR / "shared" / "ai_assets" / "generated"


def _read_dotenv() -> dict[str, str]:
    data: dict[str, str] = {}
    if not ENV_PATH.exists():
        return data
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def upsert_dotenv(updates: dict[str, str]) -> None:
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    clean_updates = {k: str(v).strip() for k, v in updates.items() if str(v).strip()}
    kept = []
    for ln in lines:
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in clean_updates:
                continue
        kept.append(ln)
    for k, v in clean_updates.items():
        kept.append(f"{k}={v}")
    ENV_PATH.write_text("\n".join(kept) + "\n", encoding="utf-8")


# ---------------- Provider selection ----------------

def get_active_media_provider() -> str:
    env = _read_dotenv()
    p = (env.get("MEDIA_PROVIDER") or os.getenv("MEDIA_PROVIDER", "")).strip().lower()
    if p in ("bailian", "openai"):
        return p
    if get_bailian_config()["api_key"]:
        return "bailian"
    if get_openai_config()["api_key"]:
        return "openai"
    return "bailian"


# ---------------- Alibaba Bailian (DashScope) ----------------

def _split_bailian_urls(base_url: str) -> tuple[str, str]:
    """Return (openai_compat_v1_url, native_origin_url) without duplicating /compatible-mode/v1."""
    b = base_url.strip().rstrip("/")
    if not b:
        b = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    from urllib.parse import urlparse

    parsed = urlparse(b)
    origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else b
    low = b.lower()
    if low.endswith("/v1") or "/compatible-mode/v1" in low:
        compat = b
    elif low.endswith("/compatible-mode"):
        compat = b + "/v1"
    else:
        compat = b + "/compatible-mode/v1"
    return compat.rstrip("/"), origin.rstrip("/")


def get_bailian_config() -> dict[str, str]:
    env = _read_dotenv()
    api_key = env.get("DASHSCOPE_API_KEY") or os.getenv("DASHSCOPE_API_KEY", "")
    base_url = (env.get("DASHSCOPE_BASE_URL") or os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")).rstrip("/")
    image_model = env.get("DASHSCOPE_IMAGE_MODEL") or os.getenv("DASHSCOPE_IMAGE_MODEL", "qwen-image-plus")
    tts_model = env.get("DASHSCOPE_TTS_MODEL") or os.getenv("DASHSCOPE_TTS_MODEL", "qwen-tts")
    tts_voice = env.get("DASHSCOPE_TTS_VOICE") or os.getenv("DASHSCOPE_TTS_VOICE", "Cherry")
    stt_model = env.get("DASHSCOPE_STT_MODEL") or os.getenv("DASHSCOPE_STT_MODEL", "qwen-audio-asr")
    return {
        "api_key": api_key.strip(),
        "base_url": base_url,
        "image_model": image_model.strip(),
        "tts_model": tts_model.strip(),
        "tts_voice": tts_voice.strip(),
        "stt_model": stt_model.strip(),
    }


def get_bailian_public_status() -> dict[str, Any]:
    cfg = get_bailian_config()
    return {
        "configured": bool(cfg["api_key"]),
        "base_url": cfg["base_url"],
        "image_model": cfg["image_model"],
        "tts_model": cfg["tts_model"],
        "tts_voice": cfg["tts_voice"],
        "stt_model": cfg["stt_model"],
    }


def test_bailian_connection(timeout: float = 12.0) -> dict[str, Any]:
    cfg = get_bailian_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置 DASHSCOPE_API_KEY"}
    compat_url, _ = _split_bailian_urls(cfg["base_url"])
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as c:
            r = c.get(
                f"{compat_url}/models",
                headers={"Authorization": f"Bearer {cfg['api_key']}"},
            )
            if r.status_code == 200:
                models = r.json().get("data") or []
                return {"ok": True, "models_count": len(models), "endpoint": f"{compat_url}/models"}
            return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:160]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def generate_image_bailian(
    prompt: str,
    *,
    size: str = "1024x1024",
    model: str | None = None,
    out_path: Path | None = None,
    timeout: float = 75.0,
) -> dict[str, Any]:
    cfg = get_bailian_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置阿里云百炼 DASHSCOPE_API_KEY，请在总控门户右上角配置。"}
    used_model = (model or cfg["image_model"]).strip()
    compat_url, origin_url = _split_bailian_urls(cfg["base_url"])
    oai_size = size.replace("*", "x") if "*" in size else (size or "1024x1024")
    norm_size = oai_size.replace("x", "*").replace("X", "*")
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    t0 = time.perf_counter()
    img_bytes: bytes | None = None
    img_url = ""
    last_err = ""
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as c:
            # 1) Direct native DashScope multimodal-generation first (fastest & official for qwen-image-3.0 / wan2.7-image)
            if used_model.lower().startswith("wanx"):
                r = c.post(
                    f"{origin_url}/api/v1/services/aigc/text2image/image-synthesis",
                    headers={**headers, "X-DashScope-Async": "enable"},
                    json={
                        "model": used_model,
                        "input": {"prompt": prompt},
                        "parameters": {"size": norm_size if "*" in norm_size else "1024*1024", "n": 1},
                    },
                )
                if r.status_code == 200:
                    task_id = (r.json().get("output") or {}).get("task_id")
                    if task_id:
                        for _ in range(35):
                            time.sleep(1.5)
                            tr = c.get(f"{origin_url}/api/v1/tasks/{task_id}", headers={"Authorization": f"Bearer {cfg['api_key']}"})
                            td = tr.json().get("output") or {}
                            status = td.get("task_status")
                            if status == "SUCCEEDED":
                                results = td.get("results") or []
                                if results and results[0].get("url"):
                                    img_url = results[0]["url"]
                                break
                            if status in ("FAILED", "CANCELED"):
                                last_err = f"任务失败: {td.get('message') or status}"
                                break
                else:
                    last_err = f"native HTTP {r.status_code}: {r.text[:180]}"
            else:
                r = c.post(
                    f"{origin_url}/api/v1/services/aigc/multimodal-generation/generation",
                    headers=headers,
                    json={
                        "model": used_model,
                        "input": {"messages": [{"role": "user", "content": [{"text": prompt}]}]},
                        "parameters": {"size": norm_size if "*" in norm_size else "1328*1328", "prompt_extend": True, "watermark": False},
                    },
                )
                if r.status_code == 200:
                    body = r.json()
                    choices = (body.get("output") or {}).get("choices") or []
                    for ch in choices:
                        contents = (ch.get("message") or {}).get("content") or []
                        for part in contents:
                            if isinstance(part, dict) and part.get("image"):
                                img_url = part["image"]
                                break
                        if img_url:
                            break
                else:
                    last_err = f"native HTTP {r.status_code}: {r.text[:180]}"

            # 2) Fallback to OpenAI-compatible /images/generations if native didn't return
            if not img_bytes and not img_url:
                r_oai = c.post(
                    f"{compat_url}/images/generations",
                    headers=headers,
                    json={"model": used_model, "prompt": prompt, "size": oai_size, "n": 1},
                )
                if r_oai.status_code == 200:
                    body = r_oai.json()
                    item = (body.get("data") or [{}])[0]
                    if item.get("b64_json"):
                        img_bytes = base64.b64decode(item["b64_json"])
                    elif item.get("url"):
                        img_url = item["url"]
                else:
                    last_err = f"compat HTTP {r_oai.status_code}: {r_oai.text[:180]}"

            if not img_bytes and img_url:
                img_resp = c.get(img_url.replace("http://", "https://"))
                if img_resp.status_code != 200:
                    img_resp = c.get(img_url)
                img_resp.raise_for_status()
                img_bytes = img_resp.content
            if not img_bytes:
                return {"ok": False, "error": last_err or "百炼生图接口未返回图片数据"}
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)
        target = out_path or (GENERATED_DIR / f"bailian_img_{int(time.time() * 1000)}.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(img_bytes)
        return {
            "ok": True,
            "provider": "bailian",
            "model": used_model,
            "filename": target.name,
            "path": str(target),
            "bytes": len(img_bytes),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def generate_image_bailian_i2i(
    prompt: str,
    ref_image_bytes: bytes,
    *,
    size: str = "1328*1328",
    model: str | None = None,
    out_path: Path | None = None,
    timeout: float = 80.0,
) -> dict[str, Any]:
    """Image-to-Image / Reference-guided commercial poster generation via Bailian qwen-image-3.0."""
    cfg = get_bailian_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置阿里云百炼 API Key"}
    used_model = (model or cfg["image_model"]).strip()
    _, origin_url = _split_bailian_urls(cfg["base_url"])
    b64 = base64.b64encode(ref_image_bytes).decode("ascii")
    data_uri = f"data:image/jpeg;base64,{b64}"
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    t0 = time.perf_counter()
    img_url = ""
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as c:
            r = c.post(
                f"{origin_url}/api/v1/services/aigc/multimodal-generation/generation",
                headers=headers,
                json={
                    "model": used_model,
                    "input": {
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"image": data_uri},
                                    {"text": prompt},
                                ],
                            }
                        ]
                    },
                    "parameters": {
                        "size": size.replace("x", "*"),
                        "prompt_extend": True,
                        "watermark": False,
                    },
                },
            )
            if r.status_code == 200:
                choices = (r.json().get("output") or {}).get("choices") or []
                for ch in choices:
                    for part in (ch.get("message") or {}).get("content") or []:
                        if isinstance(part, dict) and part.get("image"):
                            img_url = part["image"]
                            break
                    if img_url:
                        break
            if img_url:
                img_resp = c.get(img_url.replace("http://", "https://"))
                if img_resp.status_code != 200:
                    img_resp = c.get(img_url)
                img_resp.raise_for_status()
                img_bytes = img_resp.content
                GENERATED_DIR.mkdir(parents=True, exist_ok=True)
                target = out_path or (GENERATED_DIR / f"bailian_i2i_{int(time.time() * 1000)}.png")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(img_bytes)
                return {
                    "ok": True,
                    "provider": "bailian_i2i",
                    "model": used_model,
                    "filename": target.name,
                    "path": str(target),
                    "bytes": len(img_bytes),
                    "elapsed_ms": int((time.perf_counter() - t0) * 1000),
                }
    except Exception:
        pass
    # Seamless fallback to text-to-image if i2i returns non-200
    return generate_image_bailian(prompt, size=size, model=used_model, out_path=out_path, timeout=timeout)


def generate_tts_bailian(
    text: str,
    *,
    voice: str | None = None,
    model: str | None = None,
    out_path: Path | None = None,
    timeout: float = 40.0,
) -> dict[str, Any]:
    cfg = get_bailian_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置阿里云百炼 DASHSCOPE_API_KEY，请在总控门户右上角配置。"}
    used_model = (model or cfg["tts_model"]).strip()
    used_voice = (voice or cfg["tts_voice"]).strip()
    compat_url, origin_url = _split_bailian_urls(cfg["base_url"])
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    t0 = time.perf_counter()
    audio_bytes: bytes | None = None
    ext = ".mp3"
    last_err = ""
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as c:
            # 1) Direct native DashScope multimodal-generation TTS first (fastest for qwen3-tts-flash)
            r = c.post(
                f"{origin_url}/api/v1/services/aigc/multimodal-generation/generation",
                headers=headers,
                json={
                    "model": used_model,
                    "input": {"text": text[:600], "voice": used_voice, "language_type": "Chinese"},
                },
            )
            if r.status_code == 200:
                audio_obj = (r.json().get("output") or {}).get("audio") or {}
                ext = ".wav"
                if audio_obj.get("url"):
                    au = audio_obj["url"]
                    ar = c.get(au.replace("http://", "https://"))
                    if ar.status_code != 200:
                        ar = c.get(au)
                    ar.raise_for_status()
                    audio_bytes = ar.content
                    if ".mp3" in au.lower():
                        ext = ".mp3"
                elif audio_obj.get("data"):
                    audio_bytes = base64.b64decode(audio_obj["data"])
            else:
                last_err = f"native HTTP {r.status_code}: {r.text[:180]}"

            # 2) Fallback to OpenAI-compatible /audio/speech if native didn't return
            if not audio_bytes:
                r_oai = c.post(
                    f"{compat_url}/audio/speech",
                    headers=headers,
                    json={"model": used_model, "voice": used_voice, "input": text[:1000], "response_format": "mp3"},
                )
                if r_oai.status_code == 200 and r_oai.content:
                    ctype = (r_oai.headers.get("content-type") or "").lower()
                    if "application/json" in ctype:
                        j = r_oai.json()
                        aobj = (j.get("output") or {}).get("audio") or j.get("audio") or {}
                        if isinstance(aobj, dict) and aobj.get("url"):
                            au = aobj["url"]
                            ar = c.get(au.replace("http://", "https://"))
                            if ar.status_code != 200:
                                ar = c.get(au)
                            ar.raise_for_status()
                            audio_bytes = ar.content
                            ext = ".wav" if ".wav" in au.lower() else ".mp3"
                        elif isinstance(aobj, dict) and aobj.get("data"):
                            audio_bytes = base64.b64decode(aobj["data"])
                            ext = ".wav"
                    else:
                        audio_bytes = r_oai.content
                        ext = ".wav" if "wav" in ctype else ".mp3"
                else:
                    last_err = f"compat HTTP {r_oai.status_code}: {r_oai.text[:180]}"

            if not audio_bytes:
                return {"ok": False, "error": last_err or "百炼语音接口未返回音频数据"}
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)
        target = out_path or (GENERATED_DIR / f"bailian_tts_{int(time.time() * 1000)}{ext}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(audio_bytes)
        return {
            "ok": True,
            "provider": "bailian",
            "model": used_model,
            "voice": used_voice,
            "filename": target.name,
            "path": str(target),
            "bytes": len(audio_bytes),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ---------------- OpenAI ----------------

def get_openai_config() -> dict[str, str]:
    env = _read_dotenv()
    api_key = env.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    base_url = (env.get("OPENAI_BASE_URL") or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
    image_model = env.get("OPENAI_IMAGE_MODEL") or os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
    tts_model = env.get("OPENAI_TTS_MODEL") or os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
    tts_voice = env.get("OPENAI_TTS_VOICE") or os.getenv("OPENAI_TTS_VOICE", "alloy")
    stt_model = env.get("OPENAI_STT_MODEL") or os.getenv("OPENAI_STT_MODEL", "whisper-1")
    return {
        "api_key": api_key.strip(),
        "base_url": base_url,
        "image_model": image_model.strip(),
        "tts_model": tts_model.strip(),
        "tts_voice": tts_voice.strip(),
        "stt_model": stt_model.strip(),
    }


def get_openai_public_status() -> dict[str, Any]:
    cfg = get_openai_config()
    return {
        "configured": bool(cfg["api_key"]),
        "base_url": cfg["base_url"],
        "image_model": cfg["image_model"],
        "tts_model": cfg["tts_model"],
        "tts_voice": cfg["tts_voice"],
        "stt_model": cfg["stt_model"],
    }


def test_openai_connection(timeout: float = 12.0) -> dict[str, Any]:
    cfg = get_openai_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置 OPENAI_API_KEY"}
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.get(
                f"{cfg['base_url']}/models",
                headers={"Authorization": f"Bearer {cfg['api_key']}"},
            )
            if r.status_code == 200:
                models = r.json().get("data") or []
                return {"ok": True, "models_count": len(models)}
            return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:160]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def generate_image_openai(
    prompt: str,
    *,
    size: str = "1024x1024",
    model: str | None = None,
    out_path: Path | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    cfg = get_openai_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置 OPENAI_API_KEY，请在总控门户右上角配置。"}
    used_model = (model or cfg["image_model"]).strip()
    t0 = time.perf_counter()
    payload: dict[str, Any] = {
        "model": used_model,
        "prompt": prompt,
        "size": size,
        "n": 1,
    }
    if "dall-e" in used_model.lower():
        payload["response_format"] = "b64_json"
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post(
                f"{cfg['base_url']}/images/generations",
                headers={
                    "Authorization": f"Bearer {cfg['api_key']}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            if r.status_code != 200:
                return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:220]}"}
            body = r.json()
            item = (body.get("data") or [{}])[0]
            img_bytes: bytes | None = None
            if item.get("b64_json"):
                img_bytes = base64.b64decode(item["b64_json"])
            elif item.get("url"):
                img_resp = c.get(item["url"])
                img_resp.raise_for_status()
                img_bytes = img_resp.content
            if not img_bytes:
                return {"ok": False, "error": "接口未返回图片数据"}
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)
        target = out_path or (GENERATED_DIR / f"img_{int(time.time() * 1000)}.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(img_bytes)
        return {
            "ok": True,
            "provider": "openai",
            "model": used_model,
            "filename": target.name,
            "path": str(target),
            "bytes": len(img_bytes),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def generate_tts_openai(
    text: str,
    *,
    voice: str | None = None,
    model: str | None = None,
    out_path: Path | None = None,
    timeout: float = 35.0,
) -> dict[str, Any]:
    cfg = get_openai_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置 OPENAI_API_KEY，请在总控门户右上角配置。"}
    used_model = (model or cfg["tts_model"]).strip()
    used_voice = (voice or cfg["tts_voice"]).strip()
    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post(
                f"{cfg['base_url']}/audio/speech",
                headers={
                    "Authorization": f"Bearer {cfg['api_key']}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": used_model,
                    "voice": used_voice,
                    "input": text[:2000],
                    "response_format": "mp3",
                },
            )
            if r.status_code != 200:
                return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:220]}"}
            audio_bytes = r.content
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)
        target = out_path or (GENERATED_DIR / f"tts_{int(time.time() * 1000)}.mp3")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(audio_bytes)
        return {
            "ok": True,
            "provider": "openai",
            "model": used_model,
            "voice": used_voice,
            "filename": target.name,
            "path": str(target),
            "bytes": len(audio_bytes),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def transcribe_stt_openai(
    audio_bytes: bytes,
    filename: str = "audio.wav",
    *,
    model: str | None = None,
    language: str = "zh",
    timeout: float = 35.0,
) -> dict[str, Any]:
    cfg = get_openai_config()
    if not cfg["api_key"]:
        return {"ok": False, "error": "尚未配置 OPENAI_API_KEY，请在总控门户右上角配置。"}
    used_model = (model or cfg["stt_model"]).strip()
    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post(
                f"{cfg['base_url']}/audio/transcriptions",
                headers={"Authorization": f"Bearer {cfg['api_key']}"},
                data={"model": used_model, "language": language},
                files={"file": (filename, audio_bytes, "application/octet-stream")},
            )
            if r.status_code != 200:
                return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:220]}"}
            text = str(r.json().get("text") or "").strip()
        return {
            "ok": True,
            "provider": "openai",
            "model": used_model,
            "text": text,
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ---------------- Unified Dispatch ----------------

def generate_image_auto(
    prompt: str,
    *,
    provider: str | None = None,
    size: str = "1024x1024",
    model: str | None = None,
    out_path: Path | None = None,
) -> dict[str, Any]:
    target_provider = (provider or get_active_media_provider()).strip().lower()
    if target_provider == "bailian":
        b_size = "1328*1328" if size in ("1024x1024", "") else size.replace("x", "*")
        return generate_image_bailian(prompt, size=b_size, model=model, out_path=out_path)
    return generate_image_openai(prompt, size=size, model=model, out_path=out_path)


def generate_tts_auto(
    text: str,
    *,
    provider: str | None = None,
    voice: str | None = None,
    model: str | None = None,
    out_path: Path | None = None,
) -> dict[str, Any]:
    target_provider = (provider or get_active_media_provider()).strip().lower()
    if target_provider == "bailian":
        return generate_tts_bailian(text, voice=voice, model=model, out_path=out_path)
    return generate_tts_openai(text, voice=voice, model=model, out_path=out_path)
