"""Perceptual Hash (pHash/dHash) + OpenCV ORB Similarity & Copyright Audit Engine for Order #25.

Inspired by open-source projects:
- JohannesBuchner/imagehash (BSD-2-Clause): DCT pHash & gradient dHash perceptual fingerprints
- OpenCV ORB + HSV Color Histogram: localized visual overlap & repeated-region detection
- Supports both image uploads (PNG/JPG/WEBP) and video uploads (MP4/MOV/WEBM keyframe extraction)
"""

from __future__ import annotations

import base64
import forensics_engine
import hashlib
import io
import json
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
CORPUS_DIR = BASE_DIR / "market_corpus"
CORPUS_INDEX = CORPUS_DIR / "corpus_index.json"


def _compute_phash(gray: np.ndarray) -> np.ndarray:
    """64-bit DCT perceptual hash (standard imagehash pHash algorithm)."""
    resized = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    dct = cv2.dct(resized)
    low = dct[:8, :8]
    med = float(np.median(low[1:, 1:]))
    bits = (low > med).flatten()
    return bits.astype(np.uint8)


def _compute_dhash(gray: np.ndarray) -> np.ndarray:
    """64-bit difference hash (gradient structure fingerprint)."""
    resized = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    return diff.flatten().astype(np.uint8)


def _bits_to_hex(bits: np.ndarray) -> str:
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return f"{val:016x}"


def _hamming_sim(b1: np.ndarray, b2: np.ndarray) -> tuple[int, float]:
    dist = int(np.count_nonzero(b1 != b2))
    sim = max(0.0, 1.0 - dist / 64.0)
    return dist, sim


def _color_hist(bgr: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(cv2.resize(bgr, (256, 256)), cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
    cv2.normalize(hist, hist)
    return hist.flatten()


def _orb_features(gray: np.ndarray) -> tuple[Any, Any]:
    orb = cv2.ORB_create(nfeatures=400)
    g = cv2.resize(gray, (480, 480), interpolation=cv2.INTER_AREA)
    return orb.detectAndCompute(g, None)


def _extract_frame_from_bytes(filename: str, raw: bytes) -> tuple[np.ndarray, str, dict[str, Any]]:
    ext = Path(filename or "upload.png").suffix.lower()
    if ext in {".mp4", ".mov", ".avi", ".webm", ".mkv"}:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tf.write(raw)
            tpath = Path(tf.name)
        try:
            cap = cv2.VideoCapture(str(tpath))
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            target_idx = max(0, total // 3)
            cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
            ok, frame = cap.read()
            if not ok:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = cap.read()
            cap.release()
            if not ok or frame is None:
                raise ValueError("视频关键帧解析失败")
            return frame, "video", {"frame_count": total, "fps": round(fps, 1), "sampled_frame": target_idx}
        finally:
            tpath.unlink(missing_ok=True)
    # Image decode
    with Image.open(io.BytesIO(raw)) as im:
        bgr = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    return bgr, "image", {"width": int(bgr.shape[1]), "height": int(bgr.shape[0])}


def _load_corpus() -> list[dict[str, Any]]:
    if not CORPUS_INDEX.is_file():
        return []
    items = json.loads(CORPUS_INDEX.read_text(encoding="utf-8"))
    out = []
    for it in items:
        fp = CORPUS_DIR / it["filename"]
        if not fp.is_file():
            continue
        raw = fp.read_bytes()
        bgr, _, _ = _extract_frame_from_bytes(fp.name, raw)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        ph = _compute_phash(gray)
        dh = _compute_dhash(gray)
        hist = _color_hist(bgr)
        kp, des = _orb_features(gray)
        out.append({
            **it,
            "path": fp,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "phash_bits": ph,
            "dhash_bits": dh,
            "phash_hex": _bits_to_hex(ph),
            "dhash_hex": _bits_to_hex(dh),
            "hist": hist,
            "kp": kp,
            "des": des,
            "bgr": bgr,
        })
    return out


_CORPUS_CACHE: list[dict[str, Any]] | None = None


def get_corpus() -> list[dict[str, Any]]:
    global _CORPUS_CACHE
    if _CORPUS_CACHE is None:
        _CORPUS_CACHE = _load_corpus()
    return _CORPUS_CACHE


def _build_visual_match_b64(q_bgr: np.ndarray, m_bgr: np.ndarray, kp1, des1, kp2, des2) -> tuple[str, int]:
    """Render side-by-side ORB keypoint repeat-point comparison PNG as base64 data URI."""
    q_s = cv2.resize(q_bgr, (480, 480))
    m_s = cv2.resize(m_bgr, (480, 480))
    good = []
    if des1 is not None and des2 is not None and len(kp1) > 0 and len(kp2) > 0:
        bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        matches = sorted(bf.match(des1, des2), key=lambda x: x.distance)
        good = [m for m in matches if m.distance < 48][:28]
    vis = cv2.drawMatches(
        q_s, kp1, m_s, kp2, good, None,
        matchColor=(24, 180, 140),
        singlePointColor=(180, 180, 180),
        flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS,
    )
    ok, buf = cv2.imencode(".jpg", vis, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    b64 = base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""
    return f"data:image/jpeg;base64,{b64}", len(good)


def _to_preview_b64(bgr: np.ndarray, max_side: int = 560) -> str:
    h, w = bgr.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    sm = cv2.resize(bgr, (int(w * scale), int(h * scale)))
    ok, buf = cv2.imencode(".jpg", sm, [int(cv2.IMWRITE_JPEG_QUALITY), 86])
    return f"data:image/jpeg;base64,{base64.b64encode(buf.tobytes()).decode('ascii')}" if ok else ""


def analyze_similarity(filename: str, raw: bytes) -> dict[str, Any]:
    """Run full SHA-256 + pHash + dHash + HSV + ORB similarity audit against public AIGC corpus."""
    q_bgr, media_type, media_meta = _extract_frame_from_bytes(filename, raw)
    q_gray = cv2.cvtColor(q_bgr, cv2.COLOR_BGR2GRAY)
    q_sha = hashlib.sha256(raw).hexdigest()
    q_ph = _compute_phash(q_gray)
    q_dh = _compute_dhash(q_gray)
    q_hist = _color_hist(q_bgr)
    q_kp, q_des = _orb_features(q_gray)

    corpus = get_corpus()
    ranked: list[dict[str, Any]] = []
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)

    for item in corpus:
        exact = q_sha == item["sha256"]
        p_dist, p_sim = _hamming_sim(q_ph, item["phash_bits"])
        d_dist, d_sim = _hamming_sim(q_dh, item["dhash_bits"])
        c_sim = max(0.0, float(cv2.compareHist(q_hist, item["hist"], cv2.HISTCMP_CORREL)))
        orb_matches = 0
        if q_des is not None and item["des"] is not None:
            ms = bf.match(q_des, item["des"])
            orb_matches = sum(1 for m in ms if m.distance < 48)
        orb_sim = min(1.0, orb_matches / 35.0)

        if exact:
            overall = 100.0
        else:
            overall = round((0.40 * p_sim + 0.30 * d_sim + 0.15 * c_sim + 0.15 * orb_sim) * 100.0, 1)

        points = []
        if exact:
            points.append("SHA-256 文件哈希完全一致（疑似原图直接复用）")
        if p_sim >= 0.80:
            points.append(f"pHash 感知哈希高度吻合（海明距离 {p_dist}/64，构图骨架一致）")
        elif p_sim >= 0.65:
            points.append(f"pHash 构图频域存在局部相似（海明距离 {p_dist}/64）")
        if d_sim >= 0.78:
            points.append(f"dHash 梯度轮廓高度接近（海明距离 {d_dist}/64）")
        if c_sim >= 0.70:
            points.append(f"HSV 色彩主调分布高度重合（相关系数 {c_sim:.2f}）")
        if orb_matches >= 12:
            points.append(f"ORB 局部视觉关键点命中 {orb_matches} 处重复特征")
        if not points:
            points.append("全局构图、色彩及局部特征差异显著，未发现明显重复点")

        ranked.append({
            "id": item["id"],
            "title": item["title"],
            "filename": item["filename"],
            "platform": item["platform"],
            "model_hint": item["model_hint"],
            "license": item["license"],
            "source_type": item.get("source_type", "online_public"),
            "source_url": item.get("source_url", ""),
            "image_url": f"/api/corpus/image/{item['filename']}",
            "exact_hash_match": exact,
            "duplicate_rate": overall,
            "phash_distance": p_dist,
            "phash_similarity": round(p_sim * 100, 1),
            "dhash_distance": d_dist,
            "dhash_similarity": round(d_sim * 100, 1),
            "color_similarity": round(c_sim * 100, 1),
            "orb_match_points": orb_matches,
            "phash_hex": item["phash_hex"],
            "similarity_points": points,
            "_ref": item,
        })

    online_ranked = sorted([x for x in ranked if x["source_type"] == "online_public"], key=lambda x: x["duplicate_rate"], reverse=True)
    local_ranked = sorted([x for x in ranked if x["source_type"] == "local_internal"], key=lambda x: x["duplicate_rate"], reverse=True)
    top3 = online_ranked[:3]
    local_top2 = local_ranked[:2]
    best = top3[0] if top3 else (local_top2[0] if local_top2 else None)

    match_vis_b64 = ""
    vis_points = 0
    if best is not None:
        ref = best["_ref"]
        match_vis_b64, vis_points = _build_visual_match_b64(q_bgr, ref["bgr"], q_kp, q_des, ref["kp"], ref["des"])

    for r in top3 + local_top2:
        r.pop("_ref", None)

    top_rate = best["duplicate_rate"] if best else 0.0
    if top_rate >= 82.0:
        risk_level, risk_label = "high", "高重复风险（高度疑似撞图/二次改图，建议核验版权授权）"
    elif top_rate >= 62.0:
        risk_level, risk_label = "medium", "中度相似提醒（存在构图或色彩借鉴，建议人工复核差异）"
    else:
        risk_level, risk_label = "low", "低重复风险（与全网公开参考库差异显著，原创度良好）"

    return {
        "filename": filename,
        "media_type": media_type,
        "media_meta": media_meta,
        "forensics": forensics_engine.analyze(raw if media_type=="image" else None, q_bgr),
        "preview_data_url": _to_preview_b64(q_bgr),
        "fingerprints": {
            "sha256": q_sha,
            "phash": _bits_to_hex(q_ph),
            "dhash": _bits_to_hex(q_dh),
        },
        "corpus_size": len(online_ranked),
        "local_corpus_size": len(local_ranked),
        "top_duplicate_rate": top_rate,
        "risk_level": risk_level,
        "risk_label": risk_label,
        "match_visual_data_url": match_vis_b64,
        "match_visual_points": vis_points,
        "top_matches": top3,
        "local_matches": local_top2,
        "open_source_refs": [
            {"name": "JohannesBuchner/imagehash", "license": "BSD-2-Clause", "role": "DCT pHash + dHash 感知哈希"},
            {"name": "OpenCV ORB + HSV", "license": "Apache-2.0", "role": "局部重复特征点匹配与视频关键帧抽帧"},
            {"name": "contentauth/c2pa-python", "license": "Apache-2.0", "role": "TC260 AIGC/1.0 + C2PA 溯源兼容"},
        ],
    }
