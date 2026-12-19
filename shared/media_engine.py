"""Unified Brand DNA & Dual-Insurance Media Engine (Image/Voice/Codex fallback) for SAIG."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
AI_ASSETS_DIR = ROOT_DIR / "shared" / "ai_assets"
ART29_DIR = ROOT_DIR / "orders" / "order_29_print" / "sample_inputs" / "ai_art"

# 6 家发单方品牌 DNA（提炼自企业/机构公开形象、行业色系与文化调性）
BRAND_DNA: dict[str, dict[str, Any]] = {
    "T01": {
        "org": "江岸区公安分局（平安街区）",
        "primary": "#0f2942",
        "accent": "#2563eb",
        "alert": "#dc2626",
        "surface": "#0b1526",
        "tone": "沉稳警务蓝 · 严谨秩序 · 人工复核留痕",
    },
    "T02": {
        "org": "武汉市青年卡 · 豚豚",
        "primary": "#0d9488",
        "accent": "#38bdf8",
        "warm": "#fbbf24",
        "surface": "#f0fdfa",
        "tone": "江豚清澈青蓝 · 青春校园 · 温暖互助信任",
    },
    "T03": {
        "org": "陶仙居鱼籽炸酱面",
        "primary": "#9a3412",
        "accent": "#d97706",
        "surface": "#fffbeb",
        "tone": "武汉老字号暖陶红 · 烟火气 · 极简清晰",
    },
    "T04": {
        "org": "江岸区墨以文化",
        "primary": "#9e3a2b",
        "accent": "#1f4d4a",
        "gold": "#b4862c",
        "surface": "#faf6ef",
        "tone": "宣纸米白 · 汉口百年红砖朱砂 · 博物馆人文策展",
    },
    "T05": {
        "org": "江岸区蜂鸟创意",
        "primary": "#0f766e",
        "accent": "#f59e0b",
        "electric": "#06b6d4",
        "surface": "#0c1220",
        "tone": "蜂鸟翡翠青金 · 锐利几何 · 工业级印前与空间美陈",
    },
    "T06": {
        "org": "数命 SPU 社区",
        "primary": "#4f46e5",
        "accent": "#06b6d4",
        "warm": "#f97316",
        "surface": "#f8fafc",
        "tone": "科技社区靛蓝 · 开放共创 · 包容普惠",
    },
}


def get_curated_asset(key: str = "default") -> Path | None:
    """Return a verified high-res local AI brand visual from shared/ai_assets or order_29."""
    candidates = [
        AI_ASSETS_DIR / f"{key}.jpg",
        AI_ASSETS_DIR / f"{key}.png",
        ART29_DIR / f"{key}.jpg",
        AI_ASSETS_DIR / "event26_bagong_hall.jpg",
        AI_ASSETS_DIR / "merch22_hankou_print.jpg",
        ART29_DIR / "FN-001.jpg",
        ART29_DIR / "FN-002.jpg",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def generate_or_fallback_image(
    prompt: str,
    out_path: Path,
    *,
    fallback_key: str = "FN-001",
    size: str = "1536x1024",
    timeout_sec: float = 8.0,
    allow_live_api: bool = False,
) -> dict[str, Any]:
    """
    Dual-insurance image generator:
    1) If allow_live_api=True and APINEBULA_API_KEY is configured, try live generation with strict timeout_sec.
    2) On timeout/error or fast-demo mode, seamlessly copy/adapt curated local high-res AI artwork
       so the workflow NEVER hangs or fails during a live mentor demo.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    if allow_live_api:
        try:
            from shared.openai_media_client import (
                generate_image_auto,
                get_active_media_provider,
                get_bailian_config,
                get_openai_config,
            )

            if get_bailian_config().get("api_key") or get_openai_config().get("api_key"):
                live_res = generate_image_auto(prompt, size="1024x1024", out_path=out_path)
                if live_res.get("ok") and out_path.is_file() and out_path.stat().st_size > 1024:
                    return {
                        "ok": True,
                        "mode": f"{live_res.get('provider', get_active_media_provider())}_live_api",
                        "model": live_res.get("model"),
                        "path": str(out_path),
                        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
                    }
        except Exception:
            pass

    if allow_live_api and os.getenv("APINEBULA_API_KEY"):
        helper = Path(r"C:\Users\16852\.codex\skills\apinebula-image-gen\scripts\generate_image.mjs")
        if helper.is_file():
            try:
                proc = subprocess.run(
                    ["node", str(helper), "--prompt", prompt, "--output", str(out_path), "--size", size, "--quality", "medium"],
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 1024:
                    return {
                        "ok": True,
                        "mode": "live_api",
                        "path": str(out_path),
                        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
                    }
            except Exception:
                pass

    # Seamless curated local AI visual fallback (zero hang, zero crash)
    src = get_curated_asset(fallback_key)
    if src is not None:
        img = Image.open(src).convert("RGB")
        img.save(out_path, format="PNG")
        return {
            "ok": True,
            "mode": "curated_ai_fallback",
            "source_asset": src.name,
            "path": str(out_path),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }

    # Final programmatic safety net
    img = Image.new("RGB", (1200, 800), (15, 23, 42))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, 1160, 760], outline=(56, 189, 248), width=4)
    d.text((80, 360), "SAIG Brand Visual Placeholder", fill=(248, 250, 252))
    img.save(out_path, format="PNG")
    return {
        "ok": True,
        "mode": "procedural_fallback",
        "path": str(out_path),
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }
