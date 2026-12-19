"""Shared DeepSeek 1214 LLM client for all SAIG orders."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(force: bool = False) -> None:
    for env_path in (ROOT_DIR / ".env", Path.cwd() / ".env"):
        if not env_path.exists():
            continue
        for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and (force or k not in os.environ):
                os.environ[k] = v


_load_dotenv()

DEFAULT_BASE_URL = "http://127.0.0.1:15721/v1"
DEFAULT_MODEL = "ccs-p48398b/deepseek-v4.1-flash-1214"
DEFAULT_API_KEY = "cc-switch-local"


def get_llm_config() -> dict[str, str]:
    _load_dotenv(force=True)
    custom_key = (os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    if custom_key and custom_key != DEFAULT_API_KEY:
        base = os.getenv("DEEPSEEK_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.deepseek.com/v1"
        model = os.getenv("DEEPSEEK_MODEL") or os.getenv("LLM_MODEL") or "deepseek-chat"
        return {"base_url": base.rstrip("/"), "model": model}
    # On Huawei Cloud (SAIG_BIND_ALL=1), local 127.0.0.1:15721 proxy does not exist:
    # automatically use configured DashScope OpenAI-compatible endpoint so cloud AI runs live!
    dash_key = (os.getenv("DASHSCOPE_API_KEY") or "").strip()
    if os.getenv("SAIG_BIND_ALL") == "1" and dash_key:
        base = os.getenv("DASHSCOPE_BASE_URL") or "https://dashscope.aliyuncs.com/compatible-mode/v1"
        model = os.getenv("CLOUD_LLM_MODEL") or "qwen-plus"
        return {"base_url": base.rstrip("/"), "model": model}
    return {
        "base_url": (os.getenv("DEEPSEEK_BASE_URL") or DEFAULT_BASE_URL).rstrip("/"),
        "model": os.getenv("DEEPSEEK_MODEL") or DEFAULT_MODEL,
    }


def _headers() -> dict[str, str]:
    _load_dotenv(force=True)
    custom_key = (os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    if custom_key and custom_key != DEFAULT_API_KEY:
        key = custom_key
    elif os.getenv("SAIG_BIND_ALL") == "1" and (os.getenv("DASHSCOPE_API_KEY") or "").strip():
        key = (os.getenv("DASHSCOPE_API_KEY") or "").strip()
    else:
        key = custom_key or DEFAULT_API_KEY
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    model: str | None = None,
    timeout: float = 45.0,
) -> dict[str, Any]:
    cfg = get_llm_config()
    url = f"{cfg['base_url']}/chat/completions"
    payload: dict[str, Any] = {
        "model": model or cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    t0 = time.perf_counter()
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(url, headers=_headers(), json=payload)
        resp.raise_for_status()
        data = resp.json()
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    content = data["choices"][0]["message"]["content"]
    return {
        "content": content,
        "model": data.get("model", payload["model"]),
        "elapsed_ms": elapsed_ms,
        "usage": data.get("usage", {}),
    }


async def async_chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    model: str | None = None,
    timeout: float = 45.0,
) -> dict[str, Any]:
    cfg = get_llm_config()
    url = f"{cfg['base_url']}/chat/completions"
    payload: dict[str, Any] = {
        "model": model or cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, headers=_headers(), json=payload)
        resp.raise_for_status()
        data = resp.json()
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    content = data["choices"][0]["message"]["content"]
    return {
        "content": content,
        "model": data.get("model", payload["model"]),
        "elapsed_ms": elapsed_ms,
        "usage": data.get("usage", {}),
    }


def extract_json(text: str) -> Any:
    """Extract first JSON object or array from an LLM response."""
    s = text.strip()
    if "```" in s:
        parts = s.split("```")
        for p in parts:
            p_clean = p.strip()
            if p_clean.startswith("json"):
                p_clean = p_clean[4:].strip()
            if p_clean.startswith("{") or p_clean.startswith("["):
                try:
                    return json.loads(p_clean)
                except Exception:
                    pass
    for start_ch, end_ch in (("{", "}"), ("[", "]")):
        i = s.find(start_ch)
        j = s.rfind(end_ch)
        if i != -1 and j > i:
            try:
                return json.loads(s[i : j + 1])
            except Exception:
                pass
    return json.loads(s)
