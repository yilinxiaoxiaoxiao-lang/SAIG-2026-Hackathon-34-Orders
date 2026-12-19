"""Universal Reviewer API Key Configuration Endpoints for SAIG T02-T06 & Portal.

Allows GitHub reviewers to plug in their own DeepSeek / OpenAI-compatible LLM,
Alibaba DashScope (Bailian TTS/Image), or Tavily Search API keys directly from the UI
or via HTTP API without touching source code or exposing secrets in Git.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

ROOT_DIR = Path(__file__).resolve().parent.parent

ALLOWED_KEYS = {
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_MODEL",
    "DASHSCOPE_API_KEY",
    "DASHSCOPE_BASE_URL",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "TAVILY_API_KEY",
    "SERPAPI_API_KEY",
}


def _mask(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "****"
    return s[:4] + "****" + s[-4:]


def _read_env_file(env_path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not env_path.is_file():
        return out
    for line in env_path.read_text("utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _upsert_env(env_path: Path, updates: dict[str, str]) -> None:
    lines = env_path.read_text("utf-8", errors="ignore").splitlines() if env_path.is_file() else []
    seen: set[str] = set()
    new_lines: list[str] = []
    for line in lines:
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in updates:
                new_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        new_lines.append(line)
    for k, v in updates.items():
        if k not in seen:
            new_lines.append(f"{k}={v}")
    env_path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    for k, v in updates.items():
        os.environ[k] = v


def mount_api_config_routes(app: FastAPI) -> None:
    if getattr(app.state, "_sagi_api_cfg_mounted", False):
        return
    app.state._sagi_api_cfg_mounted = True

    @app.get("/api/config/keys")
    def _get_api_keys_status() -> dict[str, Any]:
        env_map = _read_env_file(ROOT_DIR / ".env")
        getv = lambda k: os.environ.get(k) or env_map.get(k, "")
        return {
            "ok": True,
            "env_file": ".env",
            "deepseek_configured": bool(getv("DEEPSEEK_API_KEY")),
            "deepseek_base_url": getv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1",
            "deepseek_model": getv("DEEPSEEK_MODEL") or "deepseek-chat",
            "deepseek_key_masked": _mask(getv("DEEPSEEK_API_KEY")),
            "dashscope_configured": bool(getv("DASHSCOPE_API_KEY")),
            "dashscope_key_masked": _mask(getv("DASHSCOPE_API_KEY")),
            "openai_configured": bool(getv("OPENAI_API_KEY")),
            "openai_key_masked": _mask(getv("OPENAI_API_KEY")),
            "tavily_configured": bool(getv("TAVILY_API_KEY")),
        }

    @app.post("/api/config/keys")
    def _save_api_keys(payload: dict[str, Any]) -> dict[str, Any]:
        updates: dict[str, str] = {}
        for k, v in payload.items():
            uk = str(k).strip().upper()
            if uk in ALLOWED_KEYS and isinstance(v, str) and v.strip():
                updates[uk] = v.strip()
        if not updates:
            raise HTTPException(400, "请至少填写一项有效的 API Key 或 Base URL")
        _upsert_env(ROOT_DIR / ".env", updates)
        return {
            "ok": True,
            "updated_keys": sorted(updates.keys()),
            "message": f"已保存 {len(updates)} 项配置到本地 .env 并实时热生效（不会上传 GitHub）！",
        }
