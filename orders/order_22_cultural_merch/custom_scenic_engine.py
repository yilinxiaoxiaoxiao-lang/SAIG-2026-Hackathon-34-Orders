"""Custom Scenic Spot Web Research (Tavily) + DeepSeek 1214 Extraction + Bailian Live AI Art / Artistic Real-Photo Stylizer for #22."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.llm_client import chat_completion
from shared.openai_media_client import generate_image_bailian, generate_image_bailian_i2i
from shared.web_search_client import tavily_search, wikimedia_image_search


def fetch_scenic_intel(title: str, extra: str = "") -> dict[str, Any]:
    """Fetch real scenic spot facts & real photos via Tavily + synthesize architecture specs via DeepSeek 1214."""
    q = f"{title} 历史建筑 景点特色 地标 {extra}".strip()
    tv = tavily_search(q, max_results=5, include_images=True, timeout=12.0)
    snippets = "\n".join(f"- {r['title']}: {r['snippet']}" for r in (tv.get("results") or []))
    img_cands = list(tv.get("images") or [])
    if len(img_cands) < 2:
        img_cands.extend(wikimedia_image_search(title, limit=4))

    # Download up to 3 real photos of the scenic spot
    ref_photos: list[bytes] = []
    with httpx.Client(timeout=8.0, follow_redirects=True, headers={"User-Agent": "SAIG-MOYI22/1.0"}) as c:
        for item in img_cands[:8]:
            u = item.get("thumb_url") or item.get("source_url") or ""
            if not u:
                continue
            try:
                r = c.get(u)
                if r.status_code == 200 and len(r.content) > 8000:
                    Image.open(io.BytesIO(r.content)).verify()
                    ref_photos.append(r.content)
                    if len(ref_photos) >= 3:
                        break
            except Exception:
                continue

    # DeepSeek 1214 extracts real region, landmarks & 3 style art prompts (neutral fallback: never hardcode "古建门楼" for waterfalls/mountains!)
    is_nature = any(k in title for k in ("瀑布", "山", "湖", "海", "江", "河", "峡", "谷", "峰", "林", "泉", "岛", "滩", "草原", "沙漠", "梯田"))
    default_feats = (
        [title, "标志性自然地貌轮廓", "山水层次与水体形态", "地域植被与峰峦", "东方山水意境"]
        if is_nature
        else [title, "标志性核心地标轮廓", "特色空间结构与线条", "周边景观元素", "地域人文风貌"]
    )
    intel = {
        "region_cn": f"{title} · 文创特辑",
        "region_en": "CULTURAL HERITAGE",
        "spot_type": "nature" if is_nature else "landmark",
        "features": default_feats,
        "summary": f"已通过 Tavily 全网检索「{title}」公开图文资料并提取核心景观特征（商用前请人工复核）。",
        "web_sources": [{"title": r["title"], "url": r["url"]} for r in (tv.get("results") or [])[:4]],
        "style_prompts": {
            "red_brick_woodcut": f"中国传统朱砂红、松石绿、墨黑、米白四色套色木刻版画扁平插画，突出{title}标志性视觉轮廓，复古暖宣纸底色，无文字无边框",
            "republic_gold_foil": f"民国海派深藏青底色、复古鎏金细线与暖金层次的装饰艺术扁平插画，突出{title}标志性视觉轮廓，无文字无边框",
            "watercolor_sketch": f"博物馆东方留白宣纸淡彩水彩手绘插画，柔和墨线与通透水彩晕染，突出{title}标志性视觉轮廓，无文字无边框",
        },
        "ref_photos": ref_photos,
    }
    try:
        resp = chat_completion(
            [
                {
                    "role": "system",
                    "content": (
                        "你是资深文旅文创策展顾问。请严格根据真实景点类型（自然山水瀑布就写山水地貌，古建就写建筑构件，绝不可张冠李戴把瀑布写成门楼！）返回 JSON（不要多余文字）：\n"
                        '{"region_cn":"城市 / 核心景区（6字内，如 广西崇左 / 德天跨国瀑布）",'
                        '"region_en":"英文地域标语（如 CHONGZUO / DETIAN FALLS）",'
                        '"spot_type":"nature 或 architecture",'
                        '"features":["该景点最真实标志性视觉特征1","特征2","特征3","特征4","特征5"],'
                        '"summary":"60字以内对该景点真实景观/建筑特征的客观核对说明"}'
                    ),
                },
                {
                    "role": "user",
                    "content": f"景点名称：{title}\n用户补充要素：{extra or '无'}\nTavily全网检索摘要：\n{snippets or '请按真实地理与景区特征准确提炼'}",
                },
            ],
            temperature=0.2,
            max_tokens=500,
            timeout=20.0,
        )
        raw = resp["content"]
        i, j = raw.find("{"), raw.rfind("}")
        if i != -1 and j > i:
            parsed = json.loads(raw[i : j + 1])
            intel["region_cn"] = str(parsed.get("region_cn") or intel["region_cn"])
            intel["region_en"] = str(parsed.get("region_en") or intel["region_en"])
            if parsed.get("spot_type") in ("nature", "architecture"):
                intel["spot_type"] = parsed["spot_type"]
            if isinstance(parsed.get("features"), list) and parsed["features"]:
                intel["features"] = [str(x) for x in parsed["features"][:7]]
            if parsed.get("summary"):
                intel["summary"] = str(parsed["summary"])
    except Exception:
        pass

    return intel


def _stylize_real_photo(photo_bytes: bytes, style_id: str, palette: list[str]) -> Image.Image:
    """Transform a real downloaded scenic photo into distinct woodcut / gold-foil / watercolor cultural artwork."""
    im = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
    im = ImageOps.fit(im, (2760, 1740), method=Image.Resampling.LANCZOS)
    bgr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    if style_id == "red_brick_woodcut":
        # Stylized high-contrast vermilion + ink woodblock print look
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.adaptiveThreshold(cv2.medianBlur(gray, 5), 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, 4)
        smooth = cv2.bilateralFilter(bgr, 9, 75, 75)
        rgb = cv2.cvtColor(smooth, cv2.COLOR_BGR2RGB).astype(np.float32)
        # Warm vermilion / parchment grading
        rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 1.15 + 14, 0, 255)
        rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.96 + 4, 0, 255)
        rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.84, 0, 255)
        edge_mask = (edges < 128)[:, :, None]
        rgb = np.where(edge_mask, rgb * 0.35 + np.array([28, 38, 42]), rgb)
        return Image.fromarray(rgb.clip(0, 255).astype(np.uint8))
    if style_id == "republic_gold_foil":
        # Deep Prussian navy + warm amber gold highlights
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        edges = cv2.Canny(cv2.GaussianBlur(bgr, (3, 3), 0), 60, 140)
        navy = np.array([18, 36, 56], dtype=np.float32)
        gold = np.array([232, 189, 108], dtype=np.float32)
        cinnabar = np.array([156, 54, 42], dtype=np.float32)
        rgb = navy * (1.0 - gray[:, :, None]) + gold * (gray[:, :, None] ** 1.15)
        mid = np.clip(1.0 - np.abs(gray - 0.52) * 3.5, 0, 1)[:, :, None]
        rgb = rgb * (1.0 - 0.25 * mid) + cinnabar * (0.25 * mid)
        rgb[edges > 0] = np.array([248, 214, 134], dtype=np.float32)
        return Image.fromarray(rgb.clip(0, 255).astype(np.uint8))
    # watercolor_sketch
    stylized = cv2.stylization(bgr, sigma_s=60, sigma_r=0.45)
    rgb = cv2.cvtColor(stylized, cv2.COLOR_BGR2RGB)
    out = Image.fromarray(rgb)
    out = ImageEnhance.Color(out).enhance(0.88)
    out = ImageEnhance.Brightness(out).enhance(1.06)
    return out


def generate_master_vector_base(
    title: str,
    features: list[str],
    extra: str = "",
    ref_photos: list[bytes] | None = None,
    spot_type: str = "landmark",
) -> bytes | None:
    """Step 1: Abstract the REAL scenic spot (using Tavily reference photo when available) into ONE clean, tourist-free flat vector graphic emblem/illustration."""
    feat_txt = "、".join(features[:6]) if features else f"{title}标志性视觉轮廓"
    if spot_type == "nature":
        subject_rule = f"自然山水文创平面插画，严禁凭空画亭台楼阁或古建门楼！精准提炼「{title}」的真实山水地貌轮廓（{feat_txt}）"
    else:
        subject_rule = f"地标文创平面插画，精准提炼「{title}」最具辨识度的真实轮廓与标志性特征（{feat_txt}）"

    master_prompt = (
        f"高级博物馆文创平面插画母稿（彻底抽象为矢量图形设计，绝非实景照片！）。{subject_rule}，"
        f"{f'融入元素：{extra}，' if extra else ''}"
        f"采用利落清晰的扁平矢量线条与几何色块概括，像高端文创明信片与金属冰箱贴的主视觉图案。"
        f"完全去除所有人物、游客、竹筏小船、车辆、杂乱树影与真实照片质感，画面内严禁出现任何文字、印章、水印或边框。"
    )
    res = None
    if ref_photos:
        try:
            im = Image.open(io.BytesIO(ref_photos[0])).convert("RGB")
            im = ImageOps.fit(im, (1280, 960), method=Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=90)
            res = generate_image_bailian_i2i(
                f"参考图中「{title}」的真实造型与层次布局，将其彻底重构为极简扁平矢量文创插画（完全消除照片质感、完全清除所有人物和游客！）。{master_prompt}",
                buf.getvalue(),
                size="1280*960",
                timeout=38.0,
            )
        except Exception:
            res = None
    if not res or not res.get("ok"):
        res = generate_image_bailian(master_prompt, size="1280*960", timeout=38.0)
    if res.get("ok") and Path(res["path"]).is_file():
        try:
            im = Image.open(res["path"]).convert("RGB")
            im = ImageOps.fit(im, (1280, 960), method=Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=92)
            return buf.getvalue()
        except Exception:
            return None
    return None


def render_custom_artwork(
    title: str,
    region_cn: str,
    style_id: str,
    style_name: str,
    palette: list[str],
    prompt: str,
    ref_photos: list[bytes],
    font_fn,
    try_live_ai: bool = True,
    master_base_bytes: bytes | None = None,
    custom_style: str = "",
) -> tuple[Image.Image, str]:
    """Build 3000x2000 cultural artwork from ONE shared clean graphic master (zero tourists, zero photo-paste)."""
    bg, ink, red, green, gold = palette
    canvas = Image.new("RGB", (3000, 2000), bg)
    art_img: Image.Image | None = None
    source_mode = "极简文创图形母稿 + 三色画风重绘"

    cs_prefix = f"在「{custom_style}」整体艺术美学基调下，" if custom_style else ""
    style_directives = {
        "red_brick_woodcut": cs_prefix + "转为中国传统红砖朱砂、墨黑、松绿、米白四色套色木刻版画扁平插画，刀刻线条清晰，暖宣纸底色，无照片感",
        "republic_gold_foil": cs_prefix + "转为民国海派深藏青底色、复古鎏金烫金细线、朱红点缀的扁平装饰艺术插画，极简高雅几何质感，无照片感",
        "watercolor_sketch": cs_prefix + "转为博物馆东方留白宣纸淡彩水彩手绘插画，纤细钢笔建筑线稿配通透浅彩晕染，清爽雅致，无照片感",
    }

    if try_live_ai and master_base_bytes:
        locked_prompt = (
            f"请严格以参考的平面文创插画母稿为唯一构图底板，100%保持图中建筑几何轮廓、对称比例与标志性元素位置完全一致，"
            f"不要变成写实照片，不要添加任何人物、游客、文字、印章或边框。仅更换配色与技法：{style_directives.get(style_id, prompt)}。"
        )
        res = generate_image_bailian_i2i(locked_prompt, master_base_bytes, size="1280*960", timeout=38.0)
        if res.get("ok") and Path(res["path"]).is_file():
            try:
                art_img = ImageOps.fit(Image.open(res["path"]).convert("RGB"), (2760, 1740), method=Image.Resampling.LANCZOS)
                source_mode = f"无游客图形母稿同源转绘 · 百炼 {res.get('model')}"
            except Exception:
                art_img = None

    if art_img is None and master_base_bytes:
        art_img = _stylize_real_photo(master_base_bytes, style_id, palette)
        source_mode = "无游客图形母稿 + 三套文创色盘重绘"

    if art_img is None and ref_photos:
        art_img = _stylize_real_photo(ref_photos[0], style_id, palette)

    if art_img is None:
        # Clean typographic heritage poster fallback if no network image available
        art_img = Image.new("RGB", (2760, 1740), bg)
        ad = ImageDraw.Draw(art_img)
        ad.rectangle((40, 40, 2720, 1700), outline=ink, width=8)
        ad.text((1380, 820), title, fill=ink, font=font_fn(180), anchor="mm")
        ad.text((1380, 1020), region_cn, fill=red, font=font_fn(68), anchor="mm")

    canvas.paste(art_img, (120, 100))
    d = ImageDraw.Draw(canvas)
    # Museum cultural border frame
    d.rectangle((92, 72, 2908, 1868), outline=ink, width=6)
    d.rectangle((106, 86, 2894, 1854), outline=gold, width=3)
    # Top-left refined title plaque
    plaque_w = min(1050, max(540, len(title) * 115 + 180))
    d.rounded_rectangle((150, 130, 150 + plaque_w, 330), radius=14, fill=bg, outline=ink, width=4)
    d.text((195, 178), region_cn, fill=red, font=font_fn(34), anchor="lm")
    d.text((195, 260), title, fill=ink, font=font_fn(min(84, 720 // max(1, len(title)))), anchor="lm")
    # Top-right red cultural seal
    d.rounded_rectangle((2680, 135, 2830, 310), radius=10, fill=red)
    d.text((2755, 195), "墨", fill="#fff8ef", font=font_fn(62), anchor="mm")
    d.text((2755, 260), "以", fill="#fff8ef", font=font_fn(62), anchor="mm")
    # Bottom disclosure & collection footer
    d.text((120, 1930), f"{region_cn}  /  {title}  ·  {style_name}", fill=ink, font=font_fn(38), anchor="lm")
    d.text((2880, 1930), "AI 生成 · 墨以文化原创 / MOYI 22", fill=ink, font=font_fn(34), anchor="rm")
    return canvas, source_mode
