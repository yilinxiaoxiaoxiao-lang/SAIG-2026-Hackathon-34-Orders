"""Shared Tavily Web/Image Search + DeepSeek 1214 Synthesis Client for all SAIG orders."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv_tavily() -> None:
    env_path = ROOT_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


def get_serpapi_key() -> str:
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "SERPAPI_API_KEY":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return os.getenv("SERPAPI_API_KEY", "").strip()


def test_serpapi_connection(timeout: float = 12.0) -> dict[str, Any]:
    key = get_serpapi_key()
    if not key:
        return {"ok": False, "error": "尚未配置 SERPAPI_API_KEY"}
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.get("https://serpapi.com/account.json", params={"api_key": key})
            if r.status_code == 200:
                d = r.json()
                return {
                    "ok": True,
                    "plan": d.get("plan_name", ""),
                    "left": d.get("total_searches_left", d.get("plan_searches_left", "")),
                }
            return {"ok": False, "error": f"HTTP {r.status_code}: {r.text[:160]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _upload_temp_image_url(image_bytes: bytes, filename: str = "query.jpg") -> str:
    """Upload query JPEG to a short-lived anonymous host (1h auto-expire) so Google Lens can inspect it."""
    import io
    from PIL import Image

    buf = io.BytesIO()
    with Image.open(io.BytesIO(image_bytes)) as im:
        rgb = im.convert("RGB")
        rgb.thumbnail((1200, 1200))
        rgb.save(buf, format="JPEG", quality=88)
    jpg_bytes = buf.getvalue()

    with httpx.Client(timeout=12.0, follow_redirects=True) as c:
        # 1) freeimage.host (iili.io global CDN direct URL — 100% crawlable by Google Lens & Bing!)
        try:
            import base64 as _b64

            r = c.post(
                "https://freeimage.host/api/1/upload",
                data={
                    "key": "6d207e02198a847aa98d0a2a901485a5",
                    "action": "upload",
                    "source": _b64.b64encode(jpg_bytes).decode("ascii"),
                    "format": "json",
                },
            )
            if r.status_code == 200:
                u = str((r.json().get("image") or {}).get("url") or "")
                if u.startswith("http"):
                    return u
        except Exception:
            pass
        # 2) tmpfiles.org fallback
        try:
            r = c.post(
                "https://tmpfiles.org/api/v1/upload",
                files={"file": ("query.jpg", jpg_bytes, "image/jpeg")},
            )
            if r.status_code == 200:
                u = str((r.json().get("data") or {}).get("url") or "")
                if u.startswith("http"):
                    return u.replace("tmpfiles.org/", "tmpfiles.org/dl/", 1)
        except Exception:
            pass
    return ""


def serpapi_google_lens_search(image_bytes: bytes, filename: str = "query.jpg", max_results: int = 8) -> dict[str, Any]:
    """True Reverse Image Search via SerpAPI Google Lens (returns exact/visual web matches & source URLs)."""
    key = get_serpapi_key()
    if not key:
        return {"ok": False, "provider": "serpapi_unconfigured", "results": [], "images": []}
    public_url = _upload_temp_image_url(image_bytes, filename)
    if not public_url:
        return {"ok": False, "provider": "serpapi_upload_failed", "error": "临时图片中转上传失败，请检查网络", "results": [], "images": []}
    try:
        with httpx.Client(timeout=28.0) as c:
            r = c.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google_lens",
                    "url": public_url,
                    "type": "visual_matches",
                    "hl": "zh-cn",
                    "api_key": key,
                },
            )
            if r.status_code != 200:
                return {"ok": False, "provider": "serpapi_error", "error": f"HTTP {r.status_code}: {r.text[:160]}", "results": [], "images": []}
            d = r.json()
        matches = (d.get("exact_matches") or []) + (d.get("visual_matches") or [])
        images: list[dict[str, Any]] = []
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        for m in matches:
            thumb = str(m.get("thumbnail") or m.get("image") or "")
            link = str(m.get("link") or thumb)
            title = str(m.get("title") or "全网视觉匹配作品")[:60]
            source = str(m.get("source") or "Google Lens 全网原图反查")
            if not thumb or link in seen:
                continue
            seen.add(link)
            images.append({
                "title": title,
                "thumb_url": thumb,
                "source_url": link,
                "platform": f"SerpAPI Google Lens · {source}",
                "artist": source,
                "license": "以原站版权声明为准",
            })
            results.append({"title": f"{title} ({source})", "url": link, "snippet": f"Google Lens 视觉原图匹配来源：{source}"})
            if len(images) >= max_results:
                break
        return {
            "ok": True,
            "provider": "serpapi_google_lens",
            "public_url": public_url,
            "results": results,
            "images": images,
        }
    except Exception as e:
        return {"ok": False, "provider": "serpapi_error", "error": str(e), "results": [], "images": []}


def get_tavily_key() -> str:
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "TAVILY_API_KEY":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return os.getenv("TAVILY_API_KEY", "").strip()


def tavily_search(
    query: str,
    *,
    max_results: int = 5,
    include_images: bool = True,
    search_depth: str = "basic",
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Call Tavily Search API (returns web results + image URLs when TAVILY_API_KEY is configured)."""
    key = get_tavily_key()
    if not key:
        return {"ok": False, "provider": "tavily_unconfigured", "results": [], "images": []}
    payload = {
        "api_key": key,
        "query": query,
        "search_depth": search_depth,
        "max_results": max_results,
        "include_images": include_images,
        "include_image_descriptions": True,
    }
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post("https://api.tavily.com/search", json=payload)
            r.raise_for_status()
            d = r.json()
        raw_imgs = d.get("images") or []
        images = []
        for item in raw_imgs:
            if isinstance(item, str):
                images.append({"title": query, "thumb_url": item, "source_url": item, "platform": "Tavily 全网实时搜图", "artist": "公开网页来源", "license": "请以原站为准"})
            elif isinstance(item, dict) and item.get("url"):
                images.append({
                    "title": str(item.get("description") or query)[:56],
                    "thumb_url": item["url"],
                    "source_url": item["url"],
                    "platform": "Tavily 全网实时搜图",
                    "artist": "公开网页来源",
                    "license": "请以原站为准",
                })
        results = [
            {
                "title": str(x.get("title") or ""),
                "url": str(x.get("url") or ""),
                "snippet": str(x.get("content") or "")[:240],
            }
            for x in (d.get("results") or [])
        ]
        return {"ok": True, "provider": "tavily", "results": results, "images": images[:max_results]}
    except Exception as e:
        return {"ok": False, "provider": "tavily_error", "error": str(e), "results": [], "images": []}


def wikimedia_image_search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Zero-key public web image search fallback via Wikimedia Commons API (with progressive keyword relaxation)."""
    if not query.strip():
        return []
    words = [w for w in query.strip().split() if len(w) > 1]
    queries = [query.strip()]
    if len(words) >= 3:
        queries.append(f"{words[0]} {words[-1]}")
        queries.append(" ".join(words[:2]))
    if words:
        queries.append(words[-1])
    headers = {"User-Agent": "SAIG-WebSearch/1.0 (https://commons.wikimedia.org)"}
    out: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    try:
        with httpx.Client(timeout=12.0, headers=headers) as c:
            for q in queries:
                if len(out) >= limit:
                    break
                r = c.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={
                        "action": "query",
                        "generator": "search",
                        "gsrnamespace": "6",
                        "gsrsearch": q,
                        "gsrlimit": str(limit * 2),
                        "prop": "imageinfo",
                        "iiprop": "url|extmetadata",
                        "iiurlwidth": "640",
                        "format": "json",
                    },
                )
                if r.status_code != 200:
                    continue
                pages = r.json().get("query", {}).get("pages", {})
                for p in pages.values():
                    title = str(p.get("title", "")).replace("File:", "")
                    if title in seen_titles or not title.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                        continue
                    if any(bad in title.lower() for bad in ("screenshot", "cmd", "terminal", "diagram", "logo", "icon")):
                        continue
                    info = (p.get("imageinfo") or [{}])[0]
                    ext = info.get("extmetadata") or {}
                    thumb = info.get("thumburl") or info.get("url") or ""
                    desc_url = info.get("descriptionurl") or ""
                    lic = (ext.get("LicenseShortName") or {}).get("value", "Wikimedia Commons")
                    artist = re.sub(r"<[^>]+>", "", str((ext.get("Artist") or {}).get("value", "公开贡献者"))).strip()[:50]
                    if thumb:
                        seen_titles.add(title)
                        out.append({
                            "title": title[:56],
                            "thumb_url": thumb,
                            "source_url": desc_url,
                            "platform": "Wikimedia Commons (全网公开图库)",
                            "artist": artist or "公开署名",
                            "license": str(lic),
                        })
                    if len(out) >= limit:
                        break
    except Exception:
        pass
    return out


def web_search_with_deepseek(query: str, *, task_instruction: str = "", include_images: bool = True, max_results: int = 5) -> dict[str, Any]:
    """Unified Tavily -> Wikimedia fallback + DeepSeek 1214 synthesis pipeline."""
    from shared.llm_client import chat_completion

    tv = tavily_search(query, max_results=max_results, include_images=include_images)
    provider = tv["provider"]
    results = tv["results"]
    images = tv["images"]

    if include_images and not images:
        images = wikimedia_image_search(query, limit=max_results)
        if not tv["ok"]:
            provider = "wikimedia_fallback (填入 TAVILY_API_KEY 即可启用 Tavily 全网搜)"

    summary = ""
    if task_instruction:
        context = "\n".join(f"- {r['title']} ({r['url']}): {r['snippet']}" for r in results[:5])
        if not context:
            context = "\n".join(f"- 公开图片：{im['title']} ({im['source_url']})" for im in images[:5])
        try:
            resp = chat_completion(
                [
                    {"role": "system", "content": "你是严谨的中文信息核查与分析专家，严格基于提供的检索线索给出客观简洁的中文分析，不编造不存在的链接。"},
                    {"role": "user", "content": f"任务：{task_instruction}\n检索关键词：{query}\n检索结果：\n{context or '暂无外部网页摘要'}"},
                ],
                temperature=0.2,
                max_tokens=500,
                timeout=15.0,
            )
            summary = resp["content"].strip()
        except Exception:
            summary = ""

    return {
        "provider": provider,
        "tavily_configured": bool(get_tavily_key()),
        "query": query,
        "results": results,
        "images": images,
        "deepseek_summary": summary,
    }
