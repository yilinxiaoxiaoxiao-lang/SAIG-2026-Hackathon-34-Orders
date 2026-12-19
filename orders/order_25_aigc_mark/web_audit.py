"""Live Web Image Audit: Codex CLI (gpt-6.3-astra) vision + Tavily/Wikimedia real web image search + DeepSeek 1214 synthesis."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import cv2
import httpx
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.llm_client import chat_completion
from shared.web_search_client import (
    get_serpapi_key,
    get_tavily_key,
    serpapi_google_lens_search,
    tavily_search,
    wikimedia_image_search,
)
import similarity_engine as sim


def _find_codex_cmd() -> str:
    for cand in (
        r"C:\Users\16852\AppData\Roaming\npm\codex.cmd",
        shutil.which("codex.cmd") or "",
        shutil.which("codex") or "",
    ):
        if cand and Path(cand).is_file():
            return cand
    return "codex.cmd"


def _download_and_rank_live_images(query_bytes: bytes, filename: str, candidates: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str, int]:
    """Download live web candidate images and run real pHash + dHash + HSV + ORB pixel comparison."""
    q_bgr, _, _ = sim._extract_frame_from_bytes(filename, query_bytes)
    q_gray = cv2.cvtColor(q_bgr, cv2.COLOR_BGR2GRAY)
    q_ph = sim._compute_phash(q_gray)
    q_dh = sim._compute_dhash(q_gray)
    q_hist = sim._color_hist(q_bgr)
    q_kp, q_des = sim._orb_features(q_gray)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

    headers = {"User-Agent": "SAIG-AIGC-WebAudit/1.0"}
    ranked = []
    with httpx.Client(timeout=8.0, follow_redirects=True, headers=headers) as c:
        for cand in candidates[:8]:
            url = cand.get("thumb_url") or ""
            if not url:
                continue
            try:
                r = c.get(url)
                if r.status_code != 200 or len(r.content) < 4000:
                    continue
                m_bgr, _, _ = sim._extract_frame_from_bytes("web.jpg", r.content)
                m_gray = cv2.cvtColor(m_bgr, cv2.COLOR_BGR2GRAY)
                p_dist, p_sim = sim._hamming_sim(q_ph, sim._compute_phash(m_gray))
                d_dist, d_sim = sim._hamming_sim(q_dh, sim._compute_dhash(m_gray))
                c_sim = max(0.0, float(cv2.compareHist(q_hist, sim._color_hist(m_bgr), cv2.HISTCMP_CORREL)))
                m_kp, m_des = sim._orb_features(m_gray)
                orb_matches = 0
                if q_des is not None and m_des is not None:
                    orb_matches = sum(1 for m in bf.match(q_des, m_des) if m.distance < 48)
                orb_sim = min(1.0, orb_matches / 35.0)
                rate = round((0.40 * p_sim + 0.30 * d_sim + 0.15 * c_sim + 0.15 * orb_sim) * 100.0, 1)
                ranked.append({
                    **cand,
                    "duplicate_rate": rate,
                    "phash_distance": p_dist,
                    "orb_match_points": orb_matches,
                    "_bgr": m_bgr,
                    "_kp": m_kp,
                    "_des": m_des,
                })
            except Exception:
                continue

    ranked.sort(key=lambda x: x["duplicate_rate"], reverse=True)
    vis_b64, vis_pts = "", 0
    if ranked:
        top = ranked[0]
        vis_b64, vis_pts = sim._build_visual_match_b64(q_bgr, top["_bgr"], q_kp, q_des, top["_kp"], top["_des"])
    for x in ranked:
        x.pop("_bgr", None)
        x.pop("_kp", None)
        x.pop("_des", None)
    return ranked[:4], vis_b64, vis_pts


def run_codex_web_audit(image_bytes: bytes, filename: str, timeout_sec: float = 45.0) -> dict[str, Any]:
    """1) Codex 6.3 vision extracts subject & search keywords -> 2) Tavily/Wikimedia live image search -> 3) Real pixel hash/ORB comparison -> 4) DeepSeek 1214 Chinese audit report."""
    t0 = time.perf_counter()
    ext = Path(filename or "upload.jpg").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        ext = ".jpg"

    codex_data: dict[str, Any] = {}
    codex_ok = False
    err_msg = ""
    web_refs: list[dict[str, Any]] = []
    raw_candidates: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    search_provider = ""

    # Fast-lane: True Reverse Image Search via SerpAPI Google Lens FIRST (5–10s, no need to block 45s on Codex!)
    lens_status = "未配置"
    if get_serpapi_key():
        try:
            lens = serpapi_google_lens_search(image_bytes, filename, max_results=8)
        except Exception:
            lens = {"ok": False}
        lens_status = "未命中" if lens.get("ok") else "请求失败"
        if lens.get("ok") and lens.get("images"):
            search_provider = "SerpAPI Google Lens 全网以图搜原图（像素级反查）"
            for r in lens.get("results") or []:
                if r["url"] not in seen_urls:
                    seen_urls.add(r["url"])
                    web_refs.append({"title": r["title"], "url": r["url"], "note": r["snippet"][:90]})
            for img in lens.get("images") or []:
                u = img.get("thumb_url") or ""
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    raw_candidates.append(img)
            lens_status = "已命中"
            top_titles = [x["title"] for x in raw_candidates[:3]]
            codex_data = {
                "visual_summary": f"Google Lens 全网像素级反查已命中 {len(raw_candidates)} 条视觉匹配作品（最相近：{top_titles[0]}）",
                "suspected_origin": f"{top_titles[0]}（{raw_candidates[0].get('platform', '公开网络')}）",
                "search_keywords": top_titles[0],

                "similarity_findings": [f"SerpAPI Google Lens 全网视觉反查命中：{t}" for t in top_titles],
            }

    # Only invoke Codex 6.3 vision + Tavily when SerpAPI is not configured or returned no visual matches
    if not raw_candidates:
        with tempfile.TemporaryDirectory(prefix="saig_codex_audit_") as td:
            img_path = Path(td) / "query.jpg"
            try:
                q_bgr, _, _ = sim._extract_frame_from_bytes(filename, image_bytes)
                cv2.imwrite(str(img_path), q_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            except Exception:
                img_path = Path(td) / f"query{ext}"
                img_path.write_bytes(image_bytes)
            out_msg = Path(td) / "codex_out.txt"

            prompt = (
                "你现在是视觉识别与AIGC版权核查专家。请仔细查看附带图片，严格只返回一个 JSON 对象（不要输出多余文字）：\n"
                '{"visual_summary":"中文一句话描述画面核心主体、服饰/材质与具体绘画风格（如3D半写实数字绘画/赛博朋克/水彩等）",'
                '"suspected_origin":"若识别出知名作品或品牌款式请写明，否则写未发现已知公开原作",'
                '"search_keywords_zh":"4到6个精准中文搜图关键词，必须包含具体画风标签（如 古风女子 金步摇 侧光 3D写实 AIGC插画）",'
                '"search_keywords":"4到6个精准英文搜图关键词，必须包含现代画风标签如 CG digital art / AI art / 3D render，避免搜出古代油画或历史文物",'
                '"copyright_risk":"高风险 / 中风险 / 低风险",'
                '"similarity_findings":["视觉特征1","特征2"]}'
            )
            cmd = [
                _find_codex_cmd(),
                "exec",
                "-m", "gpt-6.3-astra",
                "-c", "mcp_servers={}",
                "--disable", "responses_websockets_v2",
                "--skip-git-repo-check",
                "--ephemeral",
                "-s", "read-only",
                "-i", str(img_path),
                "-o", str(out_msg),
                "-C", td,
                "-",
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    input=prompt.encode("utf-8"),
                    capture_output=True,
                    timeout=timeout_sec,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                raw = out_msg.read_text(encoding="utf-8", errors="ignore").strip() if out_msg.is_file() else proc.stdout.decode("utf-8", errors="ignore").strip()
                i, j = raw.find("{"), raw.rfind("}")
                if i != -1 and j > i:
                    codex_data = json.loads(raw[i : j + 1])
                    codex_ok = True
                else:
                    err_msg = f"Codex 返回非 JSON (exit={proc.returncode})"
            except Exception as e:
                err_msg = str(e)

    kw_en = str(codex_data.get("search_keywords") or "").strip()
    kw_zh = str(codex_data.get("search_keywords_zh") or "").strip()
    if not kw_en:
        stem = Path(filename or "").stem.replace("_", " ").replace("-", " ")
        kw_en = f"{stem} AI digital art" if stem and stem.isascii() else "AI digital artwork illustration"
    kw = f"{kw_zh} | {kw_en}" if kw_zh else kw_en

    if len(raw_candidates) < 2:
        from concurrent.futures import ThreadPoolExecutor

        queries = [q for q in (kw_zh, kw_en) if q]
        with ThreadPoolExecutor(max_workers=2) as ex:
            tv_list = list(ex.map(lambda q: tavily_search(q, max_results=5, include_images=True), queries))

        tv_ok = False
        for tv in tv_list:
            if tv.get("ok"):
                tv_ok = True
            for r in tv.get("results") or []:
                if r["url"] not in seen_urls:
                    seen_urls.add(r["url"])
                    web_refs.append({"title": r["title"], "url": r["url"], "note": r["snippet"][:90]})
            for img in tv.get("images") or []:
                u = img.get("thumb_url") or ""
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    raw_candidates.append(img)

        if not search_provider:
            search_provider = "Tavily 中英双语全网检索 API（语义以文搜图）" if tv_ok and raw_candidates else "Wikimedia Commons 全网实时搜图（兜底）"
        else:
            search_provider += " + Tavily 补充"

    if not raw_candidates:
        raw_candidates = wikimedia_image_search(kw_en, limit=6)

    # Step 3: Download real matching web images & run real pHash/ORB comparison against uploaded image!
    ranked_web, live_vis_b64, live_vis_pts = _download_and_rank_live_images(image_bytes, filename, raw_candidates[:8])

    import re
    web_hint = None
    if lens_status == "已命中":
        for hit in ranked_web:
            title = str(hit.get("title") or "")[:250]
            names = {name for pattern, name in sim.forensics_engine.MODELS if re.search(pattern, title, re.I)}
            if hit["duplicate_rate"] >= 80 and len(names) == 1:
                web_hint = sim.forensics_engine.attribution(
                    "疑似 "+names.pop(), 60, "视觉特征 + 联网反查初筛",
                    f"Lens 候选相似度 {hit['duplicate_rate']}%，标题：{title}",
                    "相似图标题不能证明原图使用了相同模型。")
                break

    # Step 4: DeepSeek 1214 synthesizes final Chinese copyright & similarity commentary
    ds_comment = ""
    try:
        top_desc = "; ".join(f"{x['title']}(重复率{x['duplicate_rate']}%, ORB={x['orb_match_points']}点)" for x in ranked_web[:3])
        ds_resp = chat_completion(
            [
                {"role": "system", "content": "你是 AIGC 版权合规复核顾问。请用简洁客观的中文（120字以内）总结本次全网图像查重比对结论与合规建议，严禁夸大。"},
                {"role": "user", "content": f"上传文件：{filename}\n视觉识别：{codex_data.get('visual_summary', kw)}\n全网搜图关键词：{kw}\n检索渠道：{search_provider}\nTop匹配结果：{top_desc or '暂无高相似公开图'}"},
            ],
            temperature=0.2,
            max_tokens=260,
            timeout=12.0,
        )
        ds_comment = ds_resp["content"].strip()
    except Exception:
        ds_comment = ""

    return {
        "ok": True,
        "model_hint": web_hint,
        "lens_status": lens_status,
        "engine": f"Codex CLI (gpt-6.3-astra) + {search_provider} + DeepSeek 1214",
        "codex_live": codex_ok,
        "tavily_configured": bool(get_tavily_key()),
        "search_provider": search_provider,
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        "error_note": err_msg,
        "visual_summary": codex_data.get("visual_summary") or f"已提取主体关键词：{kw}",
        "suspected_origin": codex_data.get("suspected_origin") or "未在已知公开名录中发现完全一致的原作",
        "search_keywords": kw,
        "copyright_risk": ("高风险" if ranked_web[0]["duplicate_rate"] >= 80 else "待人工复核") if ranked_web else "无可比图片，风险未知",
        "deepseek_report": ds_comment,
        "similarity_findings": codex_data.get("similarity_findings") or [f"已按「{kw}」全网实时检索并完成像素级 pHash/ORB 复核"],
        "web_references": web_refs,
        "live_web_images": ranked_web,
        "live_match_visual_data_url": live_vis_b64,
        "live_match_visual_points": live_vis_pts,
    }
